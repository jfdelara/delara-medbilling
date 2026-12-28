// Newfoundland and Labrador: every code has a short name of its own in NL.json ("Consultation · Office"). It is the label of a search result and of a favourite, whole on
// every screen, never under the fee; the code's page shows the full name and each printed condition as its own paragraph. The words doctors use find the codes MCP names otherwise.
// Needs Node 22+ and Google Chrome; skipped without Chrome. The names are tested in tests/pipeline/test_newfoundland_names.py.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const NL = JSON.parse(readFileSync(join(ROOT, 'data/prov/NL.json'), 'utf8')), NAME = Object.fromEntries(NL.rows.filter(r => r.n).map(r => [r.c, r.n]));
const LONG = Object.keys(NAME).sort((a, b) => NAME[b].length - NAME[a].length).slice(0, 40), ROWS = [...LONG, '101', '91354', '54254', '54256', '90312'];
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
const open = (width, more = '') => chrome.newPage({ width, height: 844, mobile: width < 700, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'NL'); localStorage.setItem('mb.skill', 'Consultations and Visits – Family Medicine'); ${more}` });
const search = (page, q) => page.eval(`(() => { const b = document.querySelector('#q'); b.value = ${JSON.stringify(q)}; document.querySelector('#qform').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); })()`).then(() => chrome.sleep(150));
// every row on the screen: its code, its label, and what is wrong with it (cut off, or covered by the fee or a button)
const rows = page => page.eval(() => [...document.querySelectorAll('#results .hit')].filter(h => h.offsetWidth && h.querySelector('.code')).map(h => {
  const l = h.querySelector('.hshort') || h.querySelector('.cdesc'), of = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); }, a = of(l), row = h.getBoundingClientRect();
  const over = [...h.querySelectorAll('.fee, .star, .rowmenu, .code')].filter(e => { const b = (e.matches('.fee') ? of(e) : e.getBoundingClientRect()); return b.width && a.right > b.left + 1 && b.right > a.left + 1 && a.bottom > b.top + 1 && b.bottom > a.top + 1; });
  return [h.querySelector('.code').textContent.trim(), l.textContent.trim(), [a.left < row.left - 1 || a.right > row.right + 1 || l.scrollWidth > l.clientWidth + 1 || l.scrollHeight > l.clientHeight + 3 ? 'cut off' : '', ...over.map(e => 'under ' + e.className)].filter(Boolean).join(', ')];
}));

for (const width of [320, 390, 744, 1280]) test(`results and favourites show the whole short name, ${width} wide`, { skip }, async () => {
  const page = await open(width); await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`);
  for (const code of ROWS) {                                                                       // on a wide screen the first result opens beside the list, which leaves the list 420 px
    await search(page, code); const row = (await rows(page)).find(r => r[0] === code); assert.deepEqual(row, [code, NAME[code], ''], `${code} as a result`);
  }
  assert.deepEqual(page.errors, []); await page.close();
  const favs = await open(width, `localStorage.setItem('mb.favs', JSON.stringify(${JSON.stringify(ROWS.map(c => 'H:NL|' + c))}))`); await favs.goto(SITE); await favs.waitFor(`document.querySelectorAll('#results .hit.compact').length > 40`); await chrome.sleep(250);
  assert.deepEqual((await rows(favs)).filter(r => ROWS.includes(r[0])), ROWS.map(c => [c, NAME[c], '']), 'as favourites');
  assert.ok(await favs.eval(() => document.documentElement.scrollWidth <= innerWidth), 'the page is not wider than the screen'); assert.deepEqual(favs.errors, []); await favs.close();
});

test('the page of a code has its full name and one paragraph for each condition', { skip }, async () => {
  const page = await open(390);
  for (const [code, count] of [['90370', 7], ['101', 0]]) {
    await page.goto(SITE + '#/code/' + code); await page.waitFor(`(document.querySelector('#detail .codebig') || {}).textContent === '${code}'`); await chrome.sleep(120);
    const got = await page.eval(() => { const d = [...document.querySelectorAll('#detail details')].find(x => /^Conditions printed with this code/.test(x.textContent.trim())); return [document.querySelector('#detail h2').textContent, d ? [...d.querySelectorAll('p')].map(p => p.textContent) : []]; });
    const row = NL.rows.find(r => r.c === code); assert.equal(got[0], row.d); assert.deepEqual(got[1], (row.nt || []).map(i => NL.meta.notes[i])); assert.equal(got[1].length, count);
  }
  assert.deepEqual(page.errors, []); await page.close();
});

test('a visit fee instead of an amount, and a service without a code of its own', { skip }, async () => {
  for (const width of [320, 1280]) {
    const page = await open(width);
    const show = async code => { await page.goto(SITE + '#/code/' + code); await page.waitFor(`(document.querySelector('#detail .codebig') || {}).textContent === '${code}'`); await chrome.sleep(120); return page.eval(() => [document.querySelector('#detail .fee.big').textContent.trim(), document.querySelector('#detail').innerText]); };
    let [fee, text] = await show('94352'); assert.equal(fee, 'Visit fee (VF)'); assert.match(text, /Anaes\. units 4/); assert.doesNotMatch(text, /Anterior packing VF/);
    [fee, text] = await show('91984'); assert.match(fee, /^\$\d/); assert.match(text, /“Clavicle - no reduction” has no code of its own: visit fee \(VF\)/);
    await search(page, 'anterior packing'); assert.match(await page.eval(() => [...document.querySelectorAll('#results .hit')].find(h => h.dataset.code === '94352').innerText), /Visit fee \(VF\)/);
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('the words doctors use find the codes', { skip }, async () => {
  const page = await open(390); await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`);
  for (const [q, code] of [['inguinal hernia', '96722'], ['femur fracture', '93208'], ['hysterectomy', '97938'], ['colles fracture', '91730'], ['nerve block', '54102'], ['flu shot', '54650'], ['vasectomy', '97580'], ['prostatectomy', '97630'], ['gallbladder', '96530'], ['holter', '54402']]) {
    await search(page, q); const got = (await rows(page)).map(r => r[0]); assert.ok(got.slice(0, 6).includes(code), `"${q}" should find ${code}, found ${got.join(' ')}`);
  }
  // the plain service stands above longer ones that only include it, although its full name ends with a heading in brackets; and that heading is still found
  for (const [q, code] of [['cholecystectomy', '96530'], ['gallbladder', '96530'], ['cataract', '98930'], ['body cast', '90918'], ['shoulder dislocation', '92018']]) {
    await search(page, q); const got = (await rows(page)).map(r => r[0]); assert.equal(got[0], code, `"${q}" should find ${code} first, found ${got.join(' ')}`);
  }
  // a number that stands for another service in another specialty's list says both, and no single specialty or place of several
  for (const [q, code, label] of [['psychiatry consultation telemedicine', '501', 'Consultation · Telemedicine'], ['interview with child', '139', 'Patients seen in scheduled after hours clinics (add) / Interview with child or adolescent, per ½ hour · Office']]) {
    await search(page, q); assert.equal(Object.fromEntries((await rows(page)).map(r => r.slice(0, 2)))[code], label, q);
  }
  await page.close();
});
