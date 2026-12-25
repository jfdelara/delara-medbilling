// Newfoundland and Labrador's emergency and on-call codes, which MCP lists outside the payment schedule: the amounts fit the screen, the specialty is
// named only where the amount depends on it, and on-call codes, named after specialties and hospitals, come up only when they are asked for.
// Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_newfoundland_newsletters.py.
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
const WANT = {
  611030: [/Tier 1: Buchans, St\. Lawrence, Whitbourne\. Tier 2: Brookfield\./, /\$40\.00 \/ \$55\.00 \/ \$80\.00/, /Newsletter 26-04/],
  650304: [/General Surgery, per hour \(Tier 1; Health Sciences Centre 0256\)/, /\$19\.88\s+Benefit|Benefit\s+\$19\.88/, /On-Call Payment Program Manual/],
  501: [/\$\d+\.\d\d/, /Family Medicine/],
};
const search = (page, q) => page.eval(`(() => { const b = document.querySelector('#q'); b.value = ${JSON.stringify(q)}; b.dispatchEvent(new Event('input', { bubbles: true })); b.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()`)
  .then(() => chrome.sleep(500)).then(() => page.eval(`[...document.querySelectorAll('#results .hit')].map(x => x.dataset.code)`));

for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) test('emergency and on-call codes: ' + screen, { skip }, async () => {
  const open = () => chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'NL'); localStorage.setItem('mb.skill', 'Consultations and Visits – Family Medicine')` });
  for (const [code, want] of Object.entries(WANT)) {
    const page = await open(); await page.goto(SITE + '#/code/' + code); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
    const text = await page.eval(() => document.querySelector('#detail').innerText);
    for (const w of want) assert.match(text, w, code);
    assert.ok(await page.eval(() => { const e = document.querySelector('#detail .fee.big'), box = e.parentElement.getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right <= box.right + 1; }), code + ': the amount stays in its box');
    assert.deepEqual(page.errors, [], code); await page.close();
  }
  const page = await open(); await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`);
  const onCall = l => l.filter(c => /^65\d{4}$/.test(c));
  for (const q of ['cardiology', 'general surgery', 'dermatology', 'call back']) { const l = await search(page, q); assert.ok(l.length, q); assert.deepEqual(onCall(l), [], q); }
  assert.ok((await search(page, 'on-call urology')).slice(0, 2).includes('650314')); assert.ok(onCall(await search(page, 'oncall')).length > 5);
  assert.deepEqual(await search(page, '650304'), ['650304']); assert.ok(onCall(await search(page, 'janeway')).length > 5);
  assert.deepEqual((await search(page, 'category b')).slice(0, 5).sort(), ['611010', '611020', '611030', '611040', '611050']);
  assert.deepEqual(page.errors, []); await page.close();
});
