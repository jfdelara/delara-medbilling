// The Northwest Territories: codes that only the Preamble prints, a code typed with or without its dash, and, in every region outside Alberta,
// "evening", "night" and "weekend" find the codes with those words and never show Alberta's hours.
// Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_northwest_territories.py.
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
const PHONE = [390, 844, true], LAPTOP = [1280, 800, false];
const open = (jur, [width, height, mobile]) => chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
const start = async (jur, screen) => { const page = await open(jur, screen); await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`); return page; };
const search = (page, q) => page.eval(`(() => { const b = document.querySelector('#q'); b.value = ${JSON.stringify(q)}; b.dispatchEvent(new Event('input', { bubbles: true })); b.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()`)
  .then(() => chrome.sleep(400)).then(() => page.eval(`({ codes: [...document.querySelectorAll('#results .hit')].map(x => x.dataset.code), hint: document.querySelector('#timehint').textContent })`));

const WANT = {
  'SV-001': [/Special visit premium, General Practice: when specially called from home or office from 08:00 to 17:00/, /\$95\.00/, /Conditions printed with this code/],
  'AH-002': [/from 00:00 to 08:00/, /75%/], 'K-500': [/Assessment by the Medical Advisor/],
  'AN-008': [/Where the total surgical benefit is \$200 or greater, additional anaesthetic procedural benefits are: AN-008 to AN-024/, /\$83\.08/], 'GS-041': [/Integumentary System › Cysts/, /\$103\.82/],
  'EM-006': [/Level II Emergency Care/, /Evening 18:00 – 24:00/, /\$117\.67/], 'GP-001': [/also lists this service as GP-001F, at \$124\.56/, /\$117\.43/],
};
for (const [name, screen] of Object.entries({ phone: PHONE, laptop: LAPTOP })) test('codes of the Northwest Territories: ' + name, { skip }, async () => {
  for (const [code, want] of Object.entries(WANT)) {
    const page = await open('NT', screen); await page.goto(SITE + '#/code/' + code); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
    const text = await page.eval(() => document.querySelector('#detail').innerText);
    for (const w of want) assert.match(text, w, code);
    assert.ok(await page.eval(() => { const e = document.querySelector('#detail .fee.big'), box = e.parentElement.getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right <= box.right + 1; }), code + ': the amount stays in its box');
    assert.deepEqual(page.errors, [], code); await page.close();
  }
  const page = await start('NT', screen);
  for (const [typed, code] of Object.entries({ 'GP-001F': 'GP-001F', gp001f: 'GP-001F', 'sv 001': 'SV-001', k500: 'K-500', 'GS-211': 'GS211', gs211: 'GS211', 'gs-210': 'GS-210' }))
    assert.deepEqual((await search(page, typed)).codes, [code], typed);
  assert.deepEqual((await search(page, 'em012')).codes, ['EM-012', 'EM-012A', 'EM-012B']);
  assert.ok((await search(page, 'weekend')).codes.includes('EM-004')); assert.equal((await search(page, 'bmi')).codes[0], 'BP-001');
  assert.deepEqual((await search(page, 'emergency evening')).codes.slice(0, 3).sort(), ['EM-002', 'EM-006', 'EM-010']);
  assert.deepEqual(page.errors, []); await page.close();
});

test("only Alberta shows Alberta's hours for an evening, a night and a weekend", { skip }, async () => {
  const find = { MB: ['saturday', '8212'], SK: ['night', '721A'], NL: ['weekend', '611020'], NT: ['night visit', 'GP-009'], YT: ['evening visit', '0251'] };
  for (const [jur, [q, code]] of Object.entries(find)) {
    const page = await start(jur, LAPTOP), r = await search(page, q);
    assert.equal(r.hint, '', jur); assert.ok(r.codes.includes(code), `${jur} ${q}: ${r.codes}`); assert.deepEqual(page.errors, [], jur); await page.close();
  }
  const page = await start('AB', LAPTOP); assert.match((await search(page, 'consult weekend')).hint, /0700-2200/); await page.close();
});
