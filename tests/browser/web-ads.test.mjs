// The ad and the Medibrisa Pass on /web/ (landing/web-ads.*, landing/web-pass.js) in a real browser: node --test tests/browser/*.test.mjs
// Needs Node 22+ and Google Chrome; skipped without Chrome. Google's script is a stand-in, so real ads are not tested here.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../..'), LIVE = 'https://feedesk.medibrisa.com/web/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const BUILD = `import importlib.util as u, sys
s = u.spec_from_file_location('lb', 'scripts/landing-bundle.py'); m = u.module_from_spec(s); s.loader.exec_module(m)
m.WEB_ADS_SLOT, m.WEB_ADS_DATE = ('1234567890', 'January 15, 2027') if sys.argv[2] == 'ads' else ('', '')
m.build(sys.argv[1])`;
// What Google's script does to the page, as far as this page depends on it
const GOOGLE = answer => `(() => { const ad = document.querySelector('ins.adsbygoogle'); window.googleRan = (window.googleRan || 0) + 1;
  if ('${answer}' === 'silent') return;
  const f = document.createElement('iframe'); f.width = ad.offsetWidth; f.height = ad.offsetHeight; f.style.border = 0; f.srcdoc = '<body style="margin:0;background:#cde">ad'; ad.append(f);
  ad.dataset.adStatus = '${answer}'; })();`;

const skip = findChrome() ? false : 'Chrome is not installed';
let chrome, dist, noAds, passKey, passCode;
before(async () => {
  if (skip) return;
  [dist, noAds] = ['ads', 'no-ads'].map(kind => { const dir = mkdtempSync(join(tmpdir(), 'mb-web-')); execFileSync('python3', ['-c', BUILD, dir, kind], { cwd: ROOT }); return dir; });
  // a pass signed with a key made for this test; the real private key is never needed
  const b64u = b => Buffer.from(b).toString('base64url'), k = await crypto.subtle.generateKey('Ed25519', true, ['sign', 'verify']);
  passKey = b64u(await crypto.subtle.exportKey('raw', k.publicKey));
  passCode = async (apps = ['feedesk']) => {
    const body = 'MBP1.' + b64u(JSON.stringify({ id: 't1', n: 'Test', a: apps, f: ['adfree'], t: '2026-12-23' }));
    return body + '.' + b64u(await crypto.subtle.sign('Ed25519', k.privateKey, new TextEncoder().encode(body)));
  };
  chrome = await launch();
});
after(async () => { await chrome?.close(); for (const dir of [dist, noAds]) if (dir) rmSync(dir, { recursive: true, force: true }); });

// The web version closed on purpose (WEB_PREVIEW_ENABLED = false in landing/web-preview.js); nothing closes it by date.
const switchOff = js => { const s = String(js), off = s.replace('var WEB_PREVIEW_ENABLED = true;', 'var WEB_PREVIEW_ENABLED = false;'); assert.notEqual(off, s, 'the switch is in web-preview.js'); return off; };
async function open({ google = 'filled', wait, at = LIVE, from = dist, saved = {}, ready = '#results .savedh', closed = false, ...opts } = {}) {
  const page = await chrome.newPage({ width: 393, height: 852, timezone: 'America/Edmonton', ...opts,
    initScript: `for (const [k, v] of Object.entries(${JSON.stringify(saved)})) if (localStorage.getItem(k) === null) localStorage.setItem(k, v);\n${opts.initScript || ''}`,
    route: async url => {
      const u = new URL(url);
      if (u.host === 'pagead2.googlesyndication.com') { await wait; return google === 'blocked' ? null : { body: GOOGLE(google), type: TYPES['.js'] }; }
      if (u.host !== new URL(at).host) return null;
      let file = join(from, decodeURIComponent(u.pathname));
      if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
      if (!existsSync(file) || u.pathname.endsWith('/sw.js')) return { status: 404, body: '' };
      const body = readFileSync(file);
      if (closed && file.endsWith('web-preview.js')) return { type: TYPES['.js'], body: switchOff(body) };
      return { type: TYPES[extname(file)], body: file.endsWith('medibrisa-pass-verify.js') ? String(body).replace(/(PUBLIC_KEY = ')[^']+/, '$1' + passKey) : body };
    } });
  page.asked = () => page.requests.filter(u => u.includes('googlesyndication'));
  page.search = async q => {
    await page.eval(`{ const q = document.getElementById('q'); q.value = ${JSON.stringify(q)}; q.dispatchEvent(new Event('input', { bubbles: true })); q.form.requestSubmit(); }`);
    await page.waitFor(`document.querySelector('#results .hit:not(.compact), #detail:not([hidden])')`);
  };
  await page.goto(at); await page.waitFor(`document.querySelector('${ready}')`); await chrome.sleep(150);
  return page;
}
const strict = page => page.eval(`new Promise(done => { const s = document.createElement('script'); s.textContent = 'window.ranInline = 1'; document.head.append(s); done(!window.ranInline); })`);
const boxes = page => page.eval(() => {
  const r = s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return { top: Math.round(b.top + scrollY), bottom: Math.round(b.bottom + scrollY), left: Math.round(b.left), right: Math.round(b.right) }; };
  return { ad: r('ins.adsbygoogle'), space: r('#webad'), main: r('#main'), detail: r('#detail'), foot: r('footer.foot'), first: r('#results .hit'), wide: document.documentElement.scrollWidth, width: innerWidth };
});

const SCREENS = {
  'iPhone SE': [320, 568, 1], 'iPhone 15': [393, 852, 1], 'iPhone 15 on its side': [852, 393, 1], 'iPhone Duo closed': [466, 678, 1], 'iPhone Duo open': [669, 951, 1],
  'iPhone Duo open, on its side': [951, 669, 1], 'small Android': [360, 740, 1], 'large Android': [412, 915, 1], 'Android tablet': [800, 1280, 1], iPad: [820, 1180, 1],
  'iPad on its side': [1180, 820, 1], 'small laptop': [1280, 720, 0], 'Mac or Windows laptop': [1440, 900, 0], 'large monitor': [1920, 1080, 0], 'narrow window': [500, 700, 0],
  'iPhone SE with double-size text': [320, 568, 1, 1], 'iPhone Duo open with double-size text': [669, 951, 1, 1], 'laptop with double-size text': [1440, 900, 0, 1],
};
const BIG_TEXT = `document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'html{font-size:200%!important;-webkit-text-size-adjust:200%!important;text-size-adjust:200%!important}'; document.head.append(s); });`;
for (const [name, [width, height, touch, big]] of Object.entries(SCREENS)) test('fits below the fee information: ' + name, { skip }, async () => {
  const page = await open({ width, height, mobile: !!touch, initScript: big ? BIG_TEXT : '' });
  assert.equal(await page.eval(`document.getElementById('webad').hidden`), true, 'no space before there is fee information');
  assert.deepEqual(page.asked(), [], 'and no request to Google');
  await page.search('consultation');
  const early = await boxes(page);
  assert.ok(early.space, 'the space opens together with the results');
  await page.waitFor(`document.querySelector('ins[data-ad-status=filled] iframe')`);
  for (const step of ['results', 'one code', 'its modifiers']) {
    if (step === 'one code') { await page.eval(`document.querySelector('#results .hit').click()`); await page.waitFor(`!document.getElementById('detail').hidden`); await chrome.sleep(200); }
    if (step === 'its modifiers') { assert.ok(await page.eval(`(() => { const lists = document.querySelectorAll('#detail details'); lists.forEach(d => { d.open = true; }); return lists.length; })()`)); await chrome.sleep(200); }
    const b = await boxes(page);
    if (step === 'results') assert.deepEqual([b.first, b.space, b.foot], [early.first, early.space, early.foot], 'nothing moves when the ad arrives');
    assert.ok(b.ad.top >= Math.max(b.main.bottom, b.detail?.bottom || 0) + 24, `${step}: ad ${b.ad.top}, page content ends ${b.main.bottom}, code panel ${b.detail?.bottom}`);
    assert.ok(b.ad.bottom <= b.foot.top, `${step}: the ad ends before the footer`);
    assert.ok(b.ad.left >= 0 && b.ad.right <= b.width && b.wide <= b.width, `${step}: the ad is ${b.ad.right - b.ad.left}px on a ${b.width}px screen`);
  }
  // the whole ad can be scrolled into view between the header and the bottom tabs
  const free = await page.eval(`(async () => { const ad = document.querySelector('ins.adsbygoogle'); ad.scrollIntoView({ block: 'center' }); await new Promise(r => setTimeout(r, 300));
    const a = ad.getBoundingClientRect(), hits = [[a.left + 2, a.top + 2], [a.right - 2, a.bottom - 2], [a.left + a.width / 2, a.top + a.height / 2]].map(([x, y]) => ad.contains(document.elementFromPoint(x, y)));
    return hits.every(Boolean); })()`);
  assert.ok(free, 'nothing covers the ad');
  assert.equal(page.asked().length, 1, 'one request per visit'); assert.deepEqual(page.errors, []);
  await page.close();
});

test('folding, turning or narrowing the screen never leaves an ad that is too wide', { skip }, async () => {
  for (const [from, to, touch] of [[[466, 678], [669, 951], 1], [[669, 951], [466, 678], 1], [[1180, 820], [820, 1180], 1], [[1440, 900], [600, 900], 0]]) {
    const page = await open({ width: from[0], height: from[1], mobile: !!touch });
    await page.search('consultation'); await page.waitFor(`document.querySelector('ins[data-ad-status=filled]')`);
    await page.resize(...to); await chrome.sleep(300);
    const b = await boxes(page); assert.ok(b.wide <= b.width && (!b.ad || b.ad.right <= b.width), `${from} to ${to}: ${JSON.stringify(b)}`);
    await page.close();
  }
});

test('an empty, blocked or silent answer closes the space without moving what is being read', { skip }, async () => {
  for (const google of ['unfilled', 'blocked', 'silent']) {
    let answer; const page = await open({ google, wait: new Promise(r => { answer = r; }), width: 1440, height: 1400 });
    if (google === 'silent') await page.eval(`{ const t = setTimeout; window.setTimeout = (f, ms, ...a) => t(f, ms === 15000 ? 300 : ms, ...a); }`);
    await page.search('03.08A'); await page.eval(`document.getElementById('webad').scrollIntoView({ block: 'center' })`); await chrome.sleep(100); answer();
    await page.waitFor(`document.querySelector('#webad.empty')`);
    assert.equal(await page.eval(`document.querySelector('ins.adsbygoogle')`), null);
    const before = await boxes(page); assert.ok(before.space, google + ': still holds its place while in view');
    await page.resize(1440, 500); await page.eval(`scrollTo(0, 0)`);
    await page.waitFor(`!document.getElementById('webad')`);
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('visitors who get no ad keep the strict policy, and Google is never contacted', { skip }, async () => {
  const cases = {
    'another address': { at: 'https://jfdelara.github.io/web/' },
    'installed app': { initScript: `{ const m = matchMedia; window.matchMedia = q => q.includes('display-mode') ? { matches: !q.includes('browser') } : m(q); }` },
    Europe: { timezone: 'Europe/Paris' }, 'French territory': { timezone: 'America/Martinique' },
    Saskatchewan: { saved: { 'mb.jur': 'SK' } }, Yukon: { saved: { 'mb.jur': 'YT' } }, 'Northwest Territories': { saved: { 'mb.jur': 'NT' } },
    'Medibrisa Pass': { saved: { 'medibrisa-pass': await passCode() } },
    'closed on purpose': { ready: '#web-preview-gate', closed: true },
  };
  for (const [name, opts] of Object.entries(cases)) {
    const page = await open(opts);
    if (!opts.ready) await page.search(opts.saved?.['mb.jur'] ? 'visit' : 'consultation');
    await chrome.sleep(900);
    assert.deepEqual(page.asked(), [], name); assert.equal(await page.eval(`document.getElementById('webad').hidden`), true, name);
    assert.equal(await strict(page), true, name + ': strict policy'); assert.deepEqual(page.errors, [], name);
    await page.close();
  }
});

test('other provinces do get the ad', { skip }, async () => {
  for (const jur of ['MB', 'NL']) { const page = await open({ saved: { 'mb.jur': jur } }); await page.search('visit'); await page.waitFor(`document.querySelector('ins[data-ad-status=filled]')`); await page.close(); }
});

test('Settings has no ad, and a Medibrisa Pass turns ads off until it is removed', { skip }, async () => {
  const page = await open(), say = () => page.eval(`document.getElementById('passSay').textContent`);
  const type = async code => { await page.eval(`{ document.getElementById('passCode').value = ${JSON.stringify(code)}; document.getElementById('passForm').requestSubmit(); }`); await chrome.sleep(250); return say(); };
  await page.search('consultation'); await page.waitFor(`document.querySelector('ins[data-ad-status=filled]')`);
  await page.eval(`document.querySelector('.tabs [data-tab=settings]').click()`); await chrome.sleep(200);
  assert.equal(await page.eval(`document.getElementById('webad')`), null);
  assert.match(await type('hello'), /starts with MBP1/);
  assert.match(await type((await passCode()).slice(0, -6) + 'AAAAAA'), /could not be checked/);
  assert.match(await type(await passCode(['claimshot'])), /different Medibrisa app/);
  assert.match(await type(' ' + await passCode() + ' '), /shows no ads/);
  assert.deepEqual(await page.eval(`[document.getElementById('passForm').hidden, document.getElementById('passOff').hidden]`), [true, false]);
  const reopen = async () => { page.requests.length = 0; await page.cdp('Page.navigate', { url: 'about:blank' }); await chrome.sleep(200); await page.goto(LIVE); await page.waitFor(`document.querySelector('#results .savedh')`); await page.search('consultation'); await chrome.sleep(900); return page.asked().length; };
  assert.equal(await reopen(), 0, 'the pass is remembered');
  await page.eval(`document.getElementById('passOff').click()`); assert.match(await say(), /comes back/);
  assert.equal(await reopen(), 1, 'and ads return once it is removed');
  await page.close();
});

test('if the web version is closed on purpose, only a Medibrisa Pass opens it', { skip }, async () => {
  const off = { closed: true };
  const shown = page => page.eval(() => Object.fromEntries(['.wpgate', '#main', '.wpbanner'].map(s => [s, !!document.querySelector(s).getClientRects().length])));
  const CLOSED = { '.wpgate': true, '#main': false, '.wpbanner': false }, OPEN = { '.wpgate': false, '#main': true, '.wpbanner': false };
  for (const from of [noAds, dist]) {
    const page = await open({ from, ...off, ready: '#gatePass' });
    assert.deepEqual(await shown(page), CLOSED);
    await page.eval(`document.querySelector('.wpgate-pass summary').click()`);
    const type = code => page.eval(`{ document.getElementById('gatePassCode').value = ${JSON.stringify(code)}; document.querySelector('#gatePass button').click(); }`);
    const damaged = (await passCode()).slice(0, -6) + 'AAAAAA';
    for (const [code, why] of [['hello', /starts with MBP1/], [damaged, /could not be checked/], [await passCode(['claimshot']), /different Medibrisa app/]]) {
      await type(code); await chrome.sleep(250);
      assert.match(await page.eval(`document.getElementById('gatePassSay').textContent`), why); assert.deepEqual(await shown(page), CLOSED);
    }
    await type(' ' + await passCode() + ' ');
    await page.waitFor(`document.querySelector('#results .savedh')`); await chrome.sleep(300);
    assert.deepEqual(await shown(page), OPEN);
    await page.search('consultation'); await chrome.sleep(900);
    assert.deepEqual(page.asked(), [], 'and it has no ad');
    if (from === dist) {
      await page.eval(`document.getElementById('passOff').click()`);
      assert.match(await page.eval(`document.getElementById('passSay').textContent`), /web version closes/);
    }
    assert.deepEqual(page.errors, []); await page.close();

    // a saved pass that is not valid, for example one that was cancelled, does not keep it open
    const bad = await open({ from, ...off, saved: { 'medibrisa-pass': damaged }, ready: '.web-preview-ended #gatePass' });
    assert.deepEqual(await shown(bad), CLOSED); await bad.search('consultation').catch(() => {}); await chrome.sleep(600);
    assert.deepEqual(bad.asked(), [], 'and nothing is asked of Google for a page that is closed'); await bad.close();
  }
  // while it is open nothing changes, with or without a pass
  for (const saved of [{}, { 'medibrisa-pass': await passCode() }, { 'medibrisa-pass': 'hello' }]) {
    const page = await open({ from: noAds, saved }); await chrome.sleep(300);
    assert.deepEqual(await shown(page), { '.wpgate': false, '#main': true, '.wpbanner': true }); assert.deepEqual(page.errors, []); await page.close();
  }
});

test('names and addresses with HTML in them still run no code, now that the policy is open', { skip }, async () => {
  const evil = `<img src=x onerror="window.hacked=1">`;
  const page = await open({ at: LIVE + '#/code/' + encodeURIComponent(evil), saved: {
    'mb.favs': JSON.stringify(['H:03.08A', 'H:' + evil]), 'mb.recent': JSON.stringify(['H:03.03A', 'I:' + evil]), 'mb.favnames': JSON.stringify({ 'H:03.08A': evil }),
    'mb.favgroups': JSON.stringify({ v: 1, sort: 'custom', groups: [{ id: 'g1', name: evil, keys: ['H:03.08A'], note: evil }] }) } });
  await chrome.sleep(400);
  await page.eval(`{ const q = document.getElementById('q'); q.value = ${JSON.stringify(evil)}; q.dispatchEvent(new Event('input', { bubbles: true })); q.form.requestSubmit(); }`); await chrome.sleep(400);
  for (const tab of ['favmanage', 'rules', 'settings', 'procedures']) { await page.eval(`location.hash = '#/${tab}'`); await chrome.sleep(250); }
  assert.equal(await page.eval(`window.hacked || 0`), 0);
  await page.close();
});
