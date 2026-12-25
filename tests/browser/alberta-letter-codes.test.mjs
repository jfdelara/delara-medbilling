// Alberta's laboratory, imaging and radiotherapy codes in the app: found by number and by the words people type, with their notes, on phone
// and computer screens. Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_alberta_letter_codes.py.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const read = f => JSON.parse(readFileSync(join(ROOT, 'data', f), 'utf8'));
const BY = Object.fromEntries(read('codes.json').map(c => [c.code, c])), META = read('meta.json');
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
async function open(hash = '', [width, height, mobile] = PHONE, skill = 'GP') {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB'); localStorage.setItem('mb.skill', '${skill}')` });
  await page.goto(SITE + hash); await page.waitFor(hash.startsWith('#/code/') ? `document.querySelector('#detail .codebig')` : `document.querySelector('#results .savedh')`); await chrome.sleep(120);
  return page;
}
const done = async (page, what) => { assert.deepEqual(page.errors, [], what); assert.deepEqual(page.blocked, [], what); await page.close(); };
const search = (page, text) => page.eval(`(() => { const e = document.querySelector('#q'); e.value = ${JSON.stringify(text)}; e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return [...document.querySelectorAll('#results .hit[data-code]')].map(h => h.dataset.code); })()`);
const fits = page => page.eval(() => document.documentElement.scrollWidth <= innerWidth && ![...document.querySelectorAll('#detail *, #results *')].some(e => e.getClientRects().length && !e.closest('.tablewrap') && e.getBoundingClientRect().right > innerWidth + 1));

test('a lettered code is found as people write it', { skip }, async () => {
  const page = await open();
  for (const [typed, code] of [['X43A', 'X43A'], ['x 43a', 'X43A'], ['x-43a', 'X43A'], ['X 43', 'X43'], ['e1', 'E1'], ['Y1', 'Y1'], ['f7', 'F7'], ['x320', 'X320']])
    assert.equal((await search(page, typed))[0], code, typed);
  assert.deepEqual((await search(page, 'X43')).slice(0, 3), ['X43', 'X43A', 'X43B']);
  await done(page);
});

test('tests and imaging are found by everyday words, in any specialty', { skip }, async () => {
  const want = { cbc: /blood count/i, tsh: /thyroid.stimulating hormone/i, 'chest x-ray': /^Chest/, 'knee x-ray': /^Knee/, 'pelvic ultrasound': /^Ultrasound, pelvis/, mammogram: /mammogra/i, 'obstetrical ultrasound': /^Ultrasound, obstetrical/ };
  for (const skill of ['GP', 'OBGY', 'PSYC']) {
    const page = await open('', PHONE, skill);
    for (const [words, name] of Object.entries(want)) { const [code] = await search(page, words); assert.match(BY[code]?.desc || '', name, `${skill}: ${words} gives ${code}`); assert.match(code, /^[EX]/, `${skill}: ${words}`); }
    assert.ok(await fits(page), skill); await done(page, skill);
  }
});

test('a procedure still comes before a test when the words name only the body part', { skip }, async () => {
  const page = await open('', PHONE, 'ORTH');
  for (const words of ['wrist', 'knee', 'shoulder']) assert.match((await search(page, words))[0], /^\d/, words);
  await done(page);
});

for (const [screen, size] of Object.entries({ phone: PHONE, laptop: LAPTOP })) test('an imaging code shows its fee, its notes and those of its headings: ' + screen, { skip }, async () => {
  const c = BY.X320, page = await open('#/code/X320', size);
  if (screen === 'phone') await page.eval(`document.querySelectorAll('#detail details').forEach(d => d.open = true)`);
  const m = await page.eval(() => { const d = document.querySelector('#detail'); return { text: d.innerText, links: [...d.querySelectorAll('a[href^="#/code/"], a[href^="#/rules/"]')].map(a => a.getAttribute('href')), icd: d.querySelectorAll('.icdrow').length, more: !!d.querySelector('#pMore')?.getClientRects().length }; });
  assert.ok(m.text.includes('$' + c.base.toFixed(2))); assert.ok(c.hn.length > 1);
  for (const k of c.hn) assert.ok(m.text.includes(`For all codes under “${META.headingNotes[k][0]}”`), k);
  for (const x of ['#/code/X317', '#/code/X337', '#/rules/11.1.1']) assert.ok(m.links.includes(x), x);   // codes and rules named in the notes open from there
  assert.ok(m.links.every(x => !x.startsWith('#/code/') || BY[x.slice(7)]));
  assert.equal(m.icd, 0); assert.match(m.text, /diagnosis follows the reason for the test/); assert.equal(m.more, false);
  assert.ok(await fits(page)); await done(page);
});

test('the most that all calls pay together is written out', { skip }, async () => {
  const max = BY['13.99K'].mods.flatMap(m => m[5] || []).find(r => r[0] === 'MAX')[2];
  const page = await open('#/code/13.99K', LAPTOP);
  assert.ok((await page.eval(`document.querySelector('#detail').innerText`)).includes('maximum $' + Number(max).toLocaleString('en-CA', { minimumFractionDigits: 2 })));
  await done(page);
});

test('the price list can be filtered by a lettered code and by plain words', { skip }, async () => {
  const page = await open('#/price', LAPTOP);
  const filter = async text => { await page.eval(`(() => { const e = document.querySelector('#pf'); e.value = ${JSON.stringify(text)}; e.dispatchEvent(new Event('input', { bubbles: true })); })()`); await chrome.sleep(300);
    return page.eval(() => [...document.querySelectorAll('#pricelist tbody tr')].map(r => r.innerText)); };
  assert.ok((await filter('x 43')).every(r => /X ?43/.test(r))); assert.ok((await filter('ultrasound')).length > 30); assert.ok((await filter('x-ray')).length > 60);
  await done(page);
});
