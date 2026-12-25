// The "Medibrisa home" link (owner's rule, 24 Dec 2026) on phones, tablets and computers: node --test tests/browser/*.test.mjs
// Needs Node 22+ and Google Chrome; skipped without Chrome. What the build puts on each page is in tests/pipeline/test_medibrisa_home.py.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../..'), SITE = 'https://feedesk.medibrisa.com/', HOME = 'https://medibrisa.com/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const BUILD = `import importlib.util as u, sys
s = u.spec_from_file_location('lb', 'scripts/landing-bundle.py'); m = u.module_from_spec(s); s.loader.exec_module(m)
m.WEB_ADS_SLOT, m.WEB_ADS_DATE = '', ''
m.build(sys.argv[1])`;

const skip = findChrome() ? false : 'Chrome is not installed';
let chrome, dist;
before(async () => {
  if (skip) return;
  dist = mkdtempSync(join(tmpdir(), 'mb-home-'));
  execFileSync('python3', ['-c', BUILD, dist], { cwd: ROOT });
  chrome = await launch();
});
after(async () => { await chrome?.close(); if (dist) rmSync(dist, { recursive: true, force: true }); });

// closed: the web version closed on purpose (WEB_PREVIEW_ENABLED = false in landing/web-preview.js); nothing closes it by date.
const routeFor = closed => async url => {
  const u = new URL(url);
  if (u.origin + '/' === HOME) return { body: '<!doctype html><title>Medibrisa</title><h1>Medibrisa</h1>', type: TYPES['.html'] };
  if (u.host !== new URL(SITE).host) return null;
  let file = join(dist, decodeURIComponent(u.pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) || u.pathname.endsWith('/sw.js')) return { status: 404, body: '' };
  let body = readFileSync(file);
  if (closed && file.endsWith('web-preview.js')) { const s = String(body); body = s.replace('var WEB_PREVIEW_ENABLED = true;', 'var WEB_PREVIEW_ENABLED = false;'); assert.notEqual(body, s); }
  return { type: TYPES[extname(file)], body };
};
const PAGES = {
  'the web app': ['web/', `document.querySelector('#results .savedh')`],
  'the page shown if the web version is closed': ['web/', `document.querySelector('.web-preview-ended #gatePass')`, '', true],
  'Get the app': [''], privacy: ['privacy.html'], terms: ['terms.html'], support: ['support.html'], licences: ['licences.html'],
  'privacy in the web app': ['web/privacy.html'], 'licences in the web app': ['web/licences.html'],
};
async function open([path, ready = `document.querySelector('header .mbhome')`, init = '', closed = false], width, height, touch, extra = '') {
  const page = await chrome.newPage({ width, height, mobile: !!touch, timezone: 'America/Edmonton', route: routeFor(closed), initScript: init + extra });
  await page.goto(SITE + path); await page.waitFor(ready); await chrome.sleep(150);
  return page;
}
const look = page => page.eval(() => {
  const bar = document.querySelector('html.web-preview-ended .wpgate-top') || document.querySelector('body > header');
  const link = bar.querySelector('.mbhome'), name = bar.querySelector('.title, .mbname'), brand = name.closest('header > :first-child') || name;   // the app's name and icon, or on the closed page just the name
  const box = e => { const b = e.getBoundingClientRect(); return { left: b.left, right: b.right, top: b.top, bottom: b.bottom }; };
  const onTop = e => { const b = e.getBoundingClientRect(), at = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!at && (at === e || e.contains(at)); };
  const m = { href: link.href, name: link.textContent.trim(), label: link.getAttribute('aria-label'), lines: link.getClientRects().length, link: box(link), brand: box(brand),
    bar: box(bar), height: bar.offsetHeight, linkOnTop: onTop(link), brandOnTop: onTop(brand), nameShown: name.clientWidth, nameFull: name.scrollWidth,
    oneRow: Math.round(link.getBoundingClientRect().height) <= 34, width: innerWidth, wide: document.documentElement.scrollWidth };
  link.style.display = 'none'; m.heightWithout = bar.offsetHeight; link.style.display = '';
  return m;
});

const SCREENS = {
  'iPhone SE': [320, 568, 1], 'small Android': [360, 740, 1], 'iPhone 15': [393, 852, 1], 'large Android': [412, 915, 1], 'iPhone 15 on its side': [852, 393, 1],
  'iPhone Duo open': [669, 951, 1], iPad: [820, 1180, 1], 'iPad on its side': [1180, 820, 1], 'small laptop': [1280, 720, 0], 'Mac or Windows laptop': [1440, 900, 0],
  'large monitor': [1920, 1080, 0],
};
for (const [screen, [width, height, touch]] of Object.entries(SCREENS)) test('in the header, on one line, covering nothing: ' + screen, { skip }, async () => {
  for (const [what, spec] of Object.entries(PAGES)) {
    const page = await open(spec, width, height, touch), m = await look(page);
    assert.deepEqual([m.href, m.name, m.label], [HOME, 'Medibrisa home', null], what);
    assert.ok(m.lines === 1 && m.oneRow, `${what}: one line`);
    assert.ok(m.link.left >= 0 && m.link.right <= m.width && m.wide <= m.width, `${what}: on the screen, ${JSON.stringify(m.link)} of ${m.width}`);
    assert.ok(m.link.top >= m.bar.top && m.link.bottom <= m.bar.bottom, `${what}: inside the header`);
    assert.ok(m.link.left >= m.brand.right, `${what}: after the app's name, not over it`);
    assert.deepEqual([m.linkOnTop, m.brandOnTop], [true, true], `${what}: nothing covers the link or the name`);
    assert.equal(m.height, m.heightWithout, `${what}: the header is no taller with the link`);
    if (width >= 375) assert.equal(m.nameShown, m.nameFull, `${what}: the whole name still fits`);
    assert.deepEqual(page.errors, [], what);
    await page.close();
  }
});

const BIG_TEXT = `document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'html{font-size:200%!important;-webkit-text-size-adjust:200%!important;text-size-adjust:200%!important}'; document.head.append(s); });`;
test('with double-size text it stays on the screen, and the name gives way', { skip }, async () => {
  for (const [width, height, touch] of [[320, 568, 1], [393, 852, 1], [1440, 900, 0]]) for (const [what, spec] of Object.entries(PAGES)) {
    const page = await open(spec, width, height, touch, BIG_TEXT), m = await look(page);
    assert.ok(m.link.left >= 0 && m.link.right <= m.width && m.wide <= m.width, `${width}px ${what}: on the screen`);
    assert.ok(m.link.left >= m.brand.right - 1, `${width}px ${what}: not over the name`);
    assert.deepEqual([m.linkOnTop, m.brandOnTop], [true, true], `${width}px ${what}: nothing covers the link or the name`);
    await page.close();
  }
});

test('it opens medibrisa.com, from the web app and from a page about the app', { skip }, async () => {
  for (const spec of [PAGES['the web app'], PAGES['the page shown if the web version is closed'], PAGES.privacy]) {
    const page = await open(spec, 393, 852, 1);
    await page.eval(`(document.querySelector('html.web-preview-ended .wpgate-top .mbhome') || document.querySelector('body > header .mbhome')).click()`);
    await page.waitFor(`location.href === '${HOME}'`);
    await page.close();
  }
});
