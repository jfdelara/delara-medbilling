// Modifiers on Alberta's code page (the only region whose data has modifiers): a phone lists the same rows, words and amounts as the laptop's
// table and the price list data, names the modifier of every maximum, and shows a definition on a tap. Needs Node 22+ and Google Chrome;
// skipped without Chrome. That the ad stays clear of the open list is in web-ads.test.mjs.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const read = f => JSON.parse(readFileSync(join(ROOT, 'data', f), 'utf8'));
const CODES = read('codes.json'), BY = Object.fromEntries(CODES.map(c => [c.code, c])), MAX = m => (m[5] || []).filter(x => x[0] === 'MAX');
const OFFICIAL = Object.fromEntries(read('modifiers.json').flatMap(t => [[t.type, t.text], ...t.codes.map(c => [t.type + ' ' + c.code, c.text])]));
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
async function open([width, height, mobile], { skill = 'GP', size = '1' } = {}) {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB'); ${skill ? `localStorage.setItem('mb.skill', '${skill}');` : ''} localStorage.setItem('mb.textsize', '${size}')` });
  await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh')`); await chrome.sleep(120);
  // opens a code with a tap on a result row: Chrome stops following the address after 200 changes in 30 seconds
  await page.eval(`window.show = code => { const b = document.createElement('button'); b.className = 'hit'; b.dataset.code = code; document.querySelector('#results').prepend(b); b.click(); b.remove(); return document.querySelector('#detail'); };
    window.text = e => e.textContent.replace(/\\s+/g, ' ').trim();`);
  return page;
}
const done = async page => { assert.deepEqual(page.errors, []); assert.deepEqual(page.blocked, []); await page.close(); };
const perCode = (page, codes, body) => page.eval(`Object.fromEntries(${JSON.stringify(codes)}.map(code => [code, (d => (${body}))(show(code))]))`);
const phoneList = (page, codes) => perCode(page, codes, `[...d.querySelectorAll('.pmod')].map(r => [text(r.querySelector('.pmk')), text(r.querySelector('.badge')), ...[...r.querySelectorAll('.pmb > :not(.pmn)')].map(text)])`);

const dollars = a => a.endsWith('%') ? a : '$' + Number(a).toLocaleString('en-CA', { minimumFractionDigits: 2 });
const label = m => m[0] === m[1] ? m[1] : m[0] + ' ' + m[1];
const wanted = m => [label(m), m[2] ? 'Explicit' : 'Implicit', ...(m[3] ? [m[3] + ' ' + (m[4] ? dollars(m[4]) : '(no amount in the price list)')] : []),
  ...(m[5] || []).map(x => x[0] === 'MAX' ? 'maximum ' + dollars(x[2]) : `calls ${x[0]}: ${x[1]} ${dollars(x[2])}`)];
// fee codes that together have every modifier, every action and every kind of amount
const seen = new Set(), SAMPLE = CODES.filter(c => (c.mods || []).map(m => JSON.stringify([m[0], m[1], m[3], /%$/.test(m[4]), !m[4], (m[5] || []).map(x => [x[1], /%$/.test(x[2])])])).filter(k => !seen.has(k) && seen.add(k)).length).map(c => c.code);

test('a phone lists the same modifiers as the price list data and the laptop table', { skip }, async () => {
  assert.ok(SAMPLE.length > 60 && new Set(SAMPLE.flatMap(c => BY[c].mods.map(m => m[1]))).size === new Set(CODES.flatMap(c => (c.mods || []).map(m => m[1]))).size);
  const phone = await open(PHONE), laptop = await open(LAPTOP);
  const list = await phoneList(phone, SAMPLE), heads = await perCode(phone, SAMPLE, `text(d.querySelector('#pMods summary'))`);
  const table = await perCode(laptop, SAMPLE, `[...[...d.querySelectorAll('h3')].find(h => text(h) === 'Modifiers (price list)').nextElementSibling.querySelectorAll('tbody tr')].map(r => [...r.cells].map(text))`);
  for (const code of SAMPLE) {
    const mods = BY[code].mods;
    assert.deepEqual(list[code], mods.map(wanted), code + ' on a phone'); assert.equal(heads[code], `Modifiers (${mods.length})`);
    assert.deepEqual(table[code], mods.map(m => [m[0], m[1], m[2] ? 'Y' : '', m[3] + (m[5] || []).map(x => x[0] === 'MAX' ? 'maximum ' + dollars(x[2]) : `calls ${x[0]}: ${x[1]} ${x[2]}`).join('; '), m[4]]), code + ' on a laptop');
  }
  await done(phone); await done(laptop);
});

test('every maximum shows without opening the list, with the modifier it belongs to', { skip }, async () => {
  const codes = CODES.filter(c => (c.mods || []).some(m => MAX(m).length)).map(c => c.code), page = await open(PHONE);
  assert.ok(codes.length > 70);
  const seenNow = await perCode(page, codes, `d.querySelector('#pMods').open ? 'open' : [...d.querySelectorAll('.pmax')].filter(p => p.getClientRects().length).map(text)`);
  for (const code of codes) {
    const want = BY[code].mods.flatMap(m => MAX(m).map(x => [label(m) + ' (', '): maximum ' + dollars(x[2])]));
    assert.equal(seenNow[code].length, want.length, code);
    want.forEach(([start, end], i) => assert.ok(seenNow[code][i].startsWith(start) && seenNow[code][i].endsWith(end), `${code}: ${seenNow[code][i]}`));
  }
  // a second neurosurgeon's maximum is below the fee of 14.49E, so it must never read as a limit on that fee
  assert.deepEqual(seenNow['14.49E'], ['2MNU (Second neurosurgeon microsurgery units): maximum $3,066.56']); assert.ok(BY['14.49E'].base > 3066.56);
  await done(page);
});

test('a tap on a modifier shows its official definition, and a second tap hides it', { skip }, async () => {
  const page = await open(PHONE), norm = s => s.replace(/\s+/g, ' ').trim();
  const rows = await perCode(page, SAMPLE, `[...d.querySelectorAll('.pmod')].map(r => [text(r.querySelector('.pmk')), text(r.querySelector('.pmd')), r.querySelector('.pmd').hidden])`);
  for (const code of SAMPLE) rows[code].forEach(([name, says, hidden], i) => { const [type, mod] = BY[code].mods[i];
    assert.ok(hidden && says && [OFFICIAL[type + ' ' + mod], OFFICIAL[type]].some(t => t && norm(t).endsWith(says)), `${code} ${name}: ${says}`); });
  const tap = () => page.eval(() => { const r = document.querySelectorAll('.pmod')[1]; r.querySelector('.pmk').click(); return [r.querySelector('.pmk').getAttribute('aria-expanded'), !!r.querySelector('.pmd').getClientRects().length, r.querySelector('.pmd').innerText]; });
  await page.eval(`show('03.03A').querySelector('#pMods summary').click()`);
  const [state, visible, says] = await tap(); assert.deepEqual([state, visible], ['true', true]); assert.match(says, /15 minutes or more/);
  assert.deepEqual((await tap()).slice(0, 2), ['false', false]);
  await done(page);
});

test('specialty rates are listed too, and a code without modifiers says so', { skip }, async () => {
  const phone = await open(PHONE), laptop = await open(LAPTOP), codes = CODES.filter(c => c.skill).map(c => c.code);
  const rates = `[...[...d.querySelectorAll('details')].find(x => /^Fee-skill rates/.test(text(x.querySelector('summary')))).querySelectorAll('tr')].map(r => [text(r.cells[0]), text(r.cells[1]), text(r.cells[2]), r.className])`;
  const [a, b] = [await perCode(phone, codes, rates), await perCode(laptop, codes, rates)];
  for (const code of codes) { assert.deepEqual(a[code], b[code], code); assert.deepEqual(a[code].map(r => [r[0], r[2]]), Object.entries(BY[code].skill).map(([k, v]) => [k, dollars(v)]), code); }
  const none = CODES.find(c => !c.mods && !c.skill).code, only = CODES.find(c => !c.mods && c.skill).code;
  const m = await perCode(phone, [none, only], `[!!d.querySelector('#pMods'), /Modifiers: none listed in the price list\\./.test(text(d))]`);
  assert.deepEqual(m, { [none]: [false, true], [only]: [false, false] });
  await done(phone); await done(laptop);
});

test('the marked specialty rate is the fee shown above it, also for a new user who has not chosen a specialty', { skip }, async () => {
  const codes = CODES.filter(c => c.skill && !c.byAssess).map(c => c.code), lists = [];
  for (const skill of [null, 'GP', 'BASE']) {
    const page = await open(PHONE, { skill }), shown = await page.eval(() => document.querySelector('#skill').value); if (skill) assert.equal(shown, skill);
    const got = await perCode(page, codes, `[text(d.querySelector('.pfee .big')), [...d.querySelectorAll('tr.hl')].map(r => [text(r.cells[0]), text(r.cells[2])])]`);
    for (const code of codes) { const c = BY[code], rate = c.skill[shown]; assert.deepEqual(got[code], [dollars(rate ?? String(c.base)), rate ? [[shown, dollars(rate)]] : []], `${skill} ${code}`); }
    lists.push(await phoneList(page, SAMPLE)); await done(page);
  }
  assert.deepEqual(lists[0], lists[1]); assert.deepEqual(lists[0], lists[2]);   // the modifiers are the same for everyone
});

test('modifiers for the time of day in the search are marked, as on a laptop', { skip }, async () => {
  const marks = {};
  for (const [name, size] of Object.entries({ PHONE, LAPTOP })) {
    const page = await open([PHONE, LAPTOP][+(name === 'LAPTOP')], { skill: 'OBGY' });
    await page.eval(`(() => { const e = document.querySelector('#q'); e.value = 'hospital visit evening'; e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()`); await chrome.sleep(300);
    marks[name] = await page.eval(`(d => [...d.querySelectorAll(${size[2]} ? '.pmod.hl .pmk' : 'tr.hl td:nth-child(2)')].map(text).map(t => t.split(' ').pop()))(show('86.9B'))`); await done(page);
  }
  assert.deepEqual(marks.PHONE, ['EV']); assert.deepEqual(marks.PHONE, marks.LAPTOP);
});

for (const [name, size, text] of [['iPhone SE', [320, 568, true], '1'], ['iPhone SE, largest text', [320, 568, true], '1.4'], ['small Android', [360, 740, true], '1'], ['iPhone', PHONE, '1.4'], ['iPhone on its side', [844, 390, true], '1'], ['iPad', [820, 1180, true], '1']])
  test('the open list fits the screen, with full-size buttons: ' + name, { skip }, async () => {
    const page = await open(size, { size: text });
    const m = await perCode(page, ['14.49H', '03.03A', '03.03D', '08.45'], `(() => { d.querySelectorAll('details').forEach(x => x.open = true); d.querySelectorAll('.pmk').forEach(b => b.click());
      const keys = [...d.querySelectorAll('.pmk')];
      return { wide: document.documentElement.scrollWidth - innerWidth, out: [...d.querySelectorAll('*')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 1).length,
        small: keys.filter(b => b.offsetWidth < 44 || b.offsetHeight < 44).length, cut: keys.filter(b => b.scrollWidth > b.clientWidth + 1).length }; })()`);
    for (const [code, x] of Object.entries(m)) assert.deepEqual(x, { wide: 0, out: 0, small: 0, cut: 0 }, code);
    await done(page);
  });
