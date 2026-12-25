// The web version stays online (JF, 25 Dec 2026): it used to close itself after 23 May 2027; now nothing closes it by date.
// node --test tests/browser/*.test.mjs. Needs Node 22+ and Google Chrome; skipped without Chrome. What the build contains is
// checked in tests/pipeline/test_web_stays_online.py; closing it on purpose, and the Medibrisa Pass, in web-ads.test.mjs.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../..'), SITE = 'https://feedesk.medibrisa.com/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const BUILD = `import importlib.util as u, sys
s = u.spec_from_file_location('lb', 'scripts/landing-bundle.py'); m = u.module_from_spec(s); s.loader.exec_module(m)
m.WEB_ADS_SLOT, m.WEB_ADS_DATE = '', ''
m.build(sys.argv[1])`;
// today, the last minute of the old free preview, the first second after it, and years later (Edmonton time)
const WHEN = { today: null, 'last minute of 23 May 2027': '2027-05-23T23:59:00-06:00', 'just after it': '2027-05-24T00:00:01-06:00',
  'June 2027': '2027-06-01T12:00:00-06:00', '2030': '2030-01-01T12:00:00-06:00', '2045': '2045-06-01T12:00:00-06:00' };
const SCREENS = { phone: [393, 852, 1], laptop: [1440, 900, 0] };

const skip = findChrome() ? false : 'Chrome is not installed';
let chrome, dist;
before(async () => {
  if (skip) return;
  dist = mkdtempSync(join(tmpdir(), 'mb-online-'));
  execFileSync('python3', ['-c', BUILD, dist], { cwd: ROOT });
  chrome = await launch();
});
after(async () => { await chrome?.close(); if (dist) rmSync(dist, { recursive: true, force: true }); });

const route = async url => {
  const u = new URL(url);
  if (u.host !== new URL(SITE).host) return null;
  let file = join(dist, decodeURIComponent(u.pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) || u.pathname.endsWith('/sw.js')) return { status: 404, body: '' };
  return { type: TYPES[extname(file)], body: readFileSync(file) };
};
async function open(path, when, [width, height, touch], saved = {}) {
  const clock = when ? `{ const t = Date.parse('${when}'); Date.now = () => t + (performance.now() | 0); }\n` : '';
  const page = await chrome.newPage({ width, height, mobile: !!touch, timezone: 'America/Edmonton', route,
    initScript: clock + `for (const [k, v] of Object.entries(${JSON.stringify(saved)})) if (localStorage.getItem(k) === null) localStorage.setItem(k, v);` });
  await page.goto(SITE + path);
  return page;
}
const state = page => page.eval(() => {
  const shown = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
  return { live: document.documentElement.classList.contains('web-preview-live'), ended: document.documentElement.classList.contains('web-preview-ended'),
    app: shown('#main'), closedPage: shown('.wpgate'), banner: shown('.wpbanner'), bannerText: document.querySelector('.wpbanner').textContent.replace(/\s+/g, ' ').trim(),
    over: window.WEB_PREVIEW_OVER, wide: document.documentElement.scrollWidth, width: innerWidth };
});

test('the web version opens and searches on any date, long after 23 May 2027', { skip }, async () => {
  for (const [what, when] of Object.entries(WHEN)) for (const [screen, size] of Object.entries(SCREENS)) {
    const page = await open('web/', when, size);
    await page.waitFor(`document.querySelector('#results .savedh')`); await chrome.sleep(150);
    const s = await state(page);
    assert.deepEqual([s.live, s.ended, s.app, s.closedPage, s.banner, s.over], [true, false, true, false, true, false], `${what}, ${screen}: ${JSON.stringify(s)}`);
    assert.match(s.bannerText, /^This is the free web version\. Get the app on the App Store · medibrisa\.com\/#apps\.$/, `${what}, ${screen}`);
    assert.ok(s.wide <= s.width, `${what}, ${screen}: no sideways scrolling`);
    await page.eval(`{ const q = document.getElementById('q'); q.value = 'consultation'; q.dispatchEvent(new Event('input', { bubbles: true })); q.form.requestSubmit(); }`);
    await page.waitFor(`document.querySelector('#results .hit:not(.compact), #detail:not([hidden])')`);
    assert.deepEqual(page.errors, [], `${what}, ${screen}: no page errors`);
    await page.close();
  }
});

test('a saved pass, good or bad, never closes it', { skip }, async () => {
  for (const saved of [{ 'medibrisa-pass': 'hello' }, { 'medibrisa-pass': 'MBP1.e30.AAAA' }]) {
    const page = await open('web/', WHEN['2030'], SCREENS.phone, saved);
    await page.waitFor(`document.querySelector('#results .savedh')`); await chrome.sleep(600);   // web-pass.js has had time to check it
    const s = await state(page);
    assert.deepEqual([s.ended, s.app, s.closedPage], [false, true, false], JSON.stringify(saved));
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('Get the app, privacy and support call it the free web version, with no end date', { skip }, async () => {
  for (const path of ['', 'privacy.html', 'support.html', 'web/privacy.html', 'web/support.html']) {
    const page = await open(path, WHEN['2045'], SCREENS.phone);
    await page.waitFor(`document.querySelector('header .mbhome')`);
    const text = await page.eval(`document.body.textContent`);   // textContent: the support answer sits in a closed <details>
    assert.match(text, /free web version/i, path || 'Get the app');
    assert.doesNotMatch(text, /May 23, 2027|23 May 2027|temporary|web preview|after that date/i, path || 'Get the app');
    if (!path) {
      assert.equal(await page.eval(`document.querySelector('.webnote a').href`), SITE + 'web/');
      assert.match(text, /Fee Desk Ad-Free goes on sale in May 2027 \(3 months free, then CA\$49\.99 a year\)\. It is not available to purchase yet\./);   // the plan's start, not an end
    }
    await page.close();
  }
});
