// Manitoba's tariffs in the app: the amount, the headings the tariff stands below, and what the manual prints below it and above its group, on phone and
// computer screens. Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_manitoba_notes.py.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const skip = findChrome() ? false : 'Chrome is not installed';
let chrome;
before(async () => { if (!skip) chrome = await launch(); });
after(async () => { await chrome?.close(); });

const route = async url => {
  const u = new URL(url); if (u.origin + '/' !== SITE) return null;
  let file = join(ROOT, decodeURIComponent(u.pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) || u.pathname.endsWith('/sw.js')) return { status: 404, body: '' };
  return { type: TYPES[extname(file)], body: readFileSync(file) };
};
const WANT = {                                                                                   // two notes stand in one text or in two paragraphs
  '3055': [/Endoscopy › Esophagus/, /Printed with this code: Below tariffs 3049, 3047 and 3048: Tariffs 3055, 3063, .+ may not be claimed in addition on the same day\./],
  '1448': [/Joints › Arthroplasty › Hip Arthroplasty/, /Conditions printed with this code\s+Tariffs 1440, 1442, 1444, 1446 and 1448 are add-ons that apply to Hip Arthroplasty only\.\s+Under “Hip Arthroplasty”: 1\) All arthroplasty fees include/],
  '5319': [/Nerve Blocks/, /Conditions printed with this code\s+Under “Nerve Blocks”: [^]+\sTariff 5319 may be claimed for major nerve blocks/],
  '4907': [/Thyroid › Investigation/],
};
for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) test('a tariff shows its amount, its headings and its notes: ' + screen, { skip }, async () => {
  for (const [code, want] of Object.entries(WANT)) {
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'MB')` });
    await page.goto(SITE + '#/code/' + code); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
    assert.match(await page.eval(() => document.querySelector('#detail').innerText), /\$\d+\.\d\d/, code);
    const text = await page.eval(() => { for (const d of document.querySelectorAll('#detail details')) d.open = true; return document.querySelector('#detail').innerText; });
    for (const w of want) assert.match(text, w, code);
    assert.equal(/printed with this code/i.test(text), want.length > 1, code);
    assert.ok(!text.includes('undefined'), code);
    assert.ok(await page.eval(() => document.documentElement.scrollWidth <= innerWidth), code + ' fits the screen');
    assert.deepEqual(page.errors, [], code); await page.close();
  }
});
