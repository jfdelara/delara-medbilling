// A new user is asked once for the specialty, a fee that depends on it says whose it is, and a search looks through the whole list: until v121 the app started
// everyone in Alberta as an obstetrician, whose searches left out all other sections. Expected amounts come from the data. Needs Node 22+ and Google Chrome.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const skip = findChrome() ? false : 'Chrome is not installed';
const data = n => JSON.parse(readFileSync(join(ROOT, 'data', n + '.json')));
const money = n => '$' + n.toLocaleString('en-CA', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const CODES = data('codes'), META = data('meta'), ICD = data('icd9').codes || data('icd9');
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
// kept: what this device remembers from before; nothing but the region for a new user
const open = async (jur, kept = {}, size = { width: 390, height: 844, mobile: true }) => {
  const first = Object.entries({ 'mb.jur': jur, ...kept }).map(([k, v]) => `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join('');
  const page = await chrome.newPage({ ...size, timezone: 'America/Edmonton', route, initScript: `if (!localStorage.getItem('mb.jur')) { ${first} }` });
  page.start = async () => { await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh')`); };
  page.find = q => page.eval(`(() => { const q = document.querySelector('#q'); q.value = ${JSON.stringify(q)}; q.form.requestSubmit(); return [...document.querySelectorAll('#results .hit')].map(h => ({ code: h.dataset.code,
    fee: h.querySelector('.fee').textContent, whose: h.querySelector('.whose')?.textContent || '', label: h.getAttribute('aria-label') })); })()`);
  page.asks = () => page.eval(() => document.querySelector('.askspec')?.innerText.replace(/\s+/g, ' ') || '');
  page.answer = v => page.eval(`(() => { const s = document.querySelector('#askSpec'); s.value = ${JSON.stringify(v)}; document.querySelector('#askSpecYes').click(); return s.value; })()`);
  await page.start(); return page;
};
// a code whose fee isn't the same for the specialty the app starts with and for another one, straight from the data
function example(jur) {
  if (jur === 'AB') { const c = CODES.find(c => c.skill && c.skill.OBGY && c.skill.GP && c.skill.OBGY !== c.skill.GP); return { code: c.code, start: +c.skill.OBGY, other: 'GP', fee: +c.skill.GP, whose: ['OBGY rate', 'GP rate'], n: META.skills.length + 1 }; }
  const D = data('prov/' + jur), n = D.meta.skills.length;
  if (jur === 'SK') { const r = D.rows.find(r => r.sp != null && r.gp != null && r.sp !== r.gp); return { code: r.c, start: r.sp, other: 'gp', fee: r.gp, whose: ['Specialist rate', 'General Practitioner rate'], n }; }
  const of = (c, s) => D.rows.filter(r => r.c === c && D.secs[r.s] === s), start = D.meta.defaultSkill;
  for (const r of D.rows.filter(r => D.secs[r.s] === start && r.f != null)) for (const s of D.meta.skills.map(s => s.code)) {
    const o = of(r.c, s); if (s !== start && of(r.c, start).length === 1 && o.length === 1 && o[0].f != null && o[0].f !== r.f) return { code: r.c, start: r.f, other: s, fee: o[0].f, whose: [/Obstetrics .* rate$/, / rate$/], n };
  }
}

test('a new user is asked once, and then sees the fees of the chosen specialty', { skip }, async () => {
  for (const jur of ['AB', 'MB', 'NL', 'SK']) {
    const x = example(jur), page = await open(jur); assert.ok(x, jur);
    assert.match(await page.asks(), jur === 'SK' ? /^Specialist or general practitioner\?/ : /^Your specialty/, jur);
    assert.equal(await page.eval(() => document.querySelector('#askSpec').options.length), x.n + 1, jur);      // "Choose…" and every specialty of the schedule
    await page.answer(''); assert.ok(await page.asks(), jur + ': nothing chosen yet');
    const hit = async () => (await page.find(x.code)).find(h => h.code === x.code);
    const same = (a, b) => b instanceof RegExp ? assert.match(a, b, jur + ' ' + x.code) : assert.equal(a, b, jur + ' ' + x.code);
    let h = await hit(); assert.equal(h.fee, money(x.start), jur + ' ' + x.code); same(h.whose, x.whose[0]); assert.ok(h.label.endsWith(h.whose), h.label); assert.ok(await page.asks(), jur);
    await page.answer(x.other);
    for (const again of [false, true]) {
      if (again) await page.start();
      h = await hit(); assert.equal(await page.asks(), '', jur); assert.equal(h.fee, money(x.fee), jur + ' ' + x.code); same(h.whose, x.whose[1]);
      assert.equal(await page.eval(() => document.querySelector('#skill').value), x.other, jur);
    }
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('"Not now" is kept, and nobody who has chosen is asked', { skip }, async () => {
  const page = await open('AB'); assert.ok(await page.asks());
  await page.eval(() => document.querySelector('#askSpecNo').click()); assert.equal(await page.asks(), '');
  await page.start(); assert.equal(await page.asks(), ''); assert.equal((await page.find(example('AB').code))[0].whose, 'OBGY rate'); await page.close();
  for (const [jur, kept] of [['AB', { 'mb.skill': 'OBGY' }], ['SK', { 'mb.skill.SK': 'gp' }], ['NT', {}], ['YT', {}]]) {   // the Northwest Territories and Yukon pay every specialty the same
    const p = await open(jur, kept); assert.equal(await p.asks(), '', jur); await p.find('consultation'); assert.equal(await p.asks(), '', jur); assert.deepEqual(p.errors, []); await p.close();
  }
});

test('every Alberta fee that depends on the specialty says whose it is', { skip }, async () => {
  for (const skill of ['OBGY', 'GP', 'BASE']) {
    const page = await open('AB', { 'mb.skill': skill }); let named = 0;
    for (const c of CODES.filter(c => c.skill || c.visit)) {
      const h = (await page.find(c.code)).find(h => h.code === c.code), all = new Set(META.skills.map(s => c.byAssess ? '' : +(c.skill?.[s.code] ?? c.base)));
      const want = skill === 'BASE' || all.size < 2 ? '' : c.skill[skill] != null ? skill + ' rate' : skill + ': schedule base';
      assert.equal(h.whose, want, skill + ' ' + c.code); if (want) named++;
      if (want) assert.equal(h.fee, money(+(c.skill[skill] ?? c.base)), skill + ' ' + c.code);
    }
    assert.ok(skill === 'BASE' ? named === 0 : named > 40, skill + ' ' + named); assert.deepEqual(page.errors, []); await page.close();
  }
});

test('a search looks through the whole schedule of Alberta, whatever the specialty', { skip }, async () => {
  const some = CODES.filter(c => c.desc && !c.list).filter((_, i) => i % 9 === 0);
  for (const skill of [null, 'OBGY', 'OPHT', 'GP']) {
    const page = await open('AB', skill ? { 'mb.skill': skill } : {}), missed = [];
    for (const c of some) if (!(await page.find(c.desc.split(/\s+/).slice(0, 14).join(' '))).some(h => h.code === c.code)) missed.push(c.code);
    assert.ok(missed.length <= some.length * 0.04, `${skill}: ${missed.length} of ${some.length}: ${missed.slice(0, 20).join(' ')}`);
    for (const word of ['tonsillectomy', 'craniotomy', 'cataract', 'hysterectomy']) assert.ok((await page.find(word)).length, `${skill}: ${word}`);
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('the codes of the chosen specialty rank higher, and nobody’s before one is chosen', { skip }, async () => {
  const roman = Object.fromEntries(CODES.map(c => [c.code, (c.section || '').split('.')[0]])), words = ['biopsy', 'excision', 'repair', 'consultation', 'laser'], order = {};
  for (const skill of [null, 'BASE', 'OBGY', 'OPHT']) { const page = await open('AB', skill ? { 'mb.skill': skill } : {}); order[skill] = []; for (const w of words) order[skill].push((await page.find(w)).map(h => h.code)); await page.close(); }
  assert.deepEqual(order.null, order.BASE);
  assert.ok(['IX', 'X', 'XI', 'XIII', 'XIV', 'XVI', 'XVII', 'XVIII', 'I'].includes(roman[order.OBGY[0][0]])); assert.equal(roman[order.OPHT[1][0]], 'IV'); assert.equal(roman[order.OPHT[2][0]], 'IV');
  assert.ok(order.OPHT[1].some(c => roman[c] !== 'IV'));      // others follow
});

test('the search for a diagnosis looks through Alberta’s whole list', { skip }, async () => {
  const some = ICD.filter((_, i) => i % 60 === 0);
  for (const [skill, pins] of [[null, false], ['GP', false], ['OBGY', true], ['ORTH', false]]) {
    const page = await open('AB', skill ? { 'mb.skill': skill } : {}); await page.eval(`location.hash = '#/icd9'`);
    const find = q => page.eval(`(() => { document.querySelector('#iq').value = ${JSON.stringify(q)}; document.querySelector('#iform').requestSubmit(); return [...document.querySelectorAll('#icdresults [data-icd]')].map(r => r.dataset.icd); })()`);
    for (const i of some) assert.equal((await find(i.code))[0], i.code, `${skill}: ${i.code}`);
    for (const word of ['pneumonia', 'asthma', 'pregnancy', 'fracture']) assert.ok((await find(word)).length > 4, `${skill}: ${word}`);
    assert.ok((await page.eval(() => document.querySelector('#icdscope').textContent)).includes(`full Alberta ICD-9 list (${ICD.length.toLocaleString('en-CA')} codes)`), skill);
    if (skill === 'OBGY') assert.match((await find('pregnancy'))[0], /^(6[3-7]\d|V2)/);
    const visit = example('AB').code; await page.eval(`location.hash = '#/code/${visit}'`); await page.waitFor(`document.querySelector('#detail').innerText.includes('${visit}')`);
    assert.equal(await page.eval(() => !!document.querySelector('#icdsug .icdrow')), pins, `${skill}: diagnoses of a pregnancy beside a visit`);   // for an obstetrician only
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('on a laptop the box beside the search ranks, it hides nothing', { skip }, async () => {
  const page = await open('AB', { 'mb.skill': 'OBGY' }, { width: 1280, height: 800 });
  assert.match(await page.eval(() => document.querySelector('#limitSkill').parentNode.textContent), /My specialty’s sections first/);
  for (const on of [true, false]) { await page.eval(`(() => { const b = document.querySelector('#limitSkill'); if (b.checked !== ${on}) b.click(); })()`); assert.ok((await page.find('tonsillectomy')).length, String(on)); }
  assert.deepEqual(page.errors, []); await page.close();
});

test('a backup carries the specialty only when one was chosen', { skip }, async () => {
  for (const [kept, want] of [[{}, undefined], [{ 'mb.skill': 'OBGY' }, 'OBGY']]) {
    const page = await open('AB', kept);
    const saved = await page.eval(`(async () => { let blob; const f = URL.createObjectURL; URL.createObjectURL = b => { blob = b; return f.call(URL, b); }; document.querySelector('#expSaved').click(); for (let i = 0; i < 40 && !blob; i++) await new Promise(r => setTimeout(r, 50)); return blob.text(); })()`);
    assert.equal(JSON.parse(saved).settings.specialty, want); assert.deepEqual(page.errors, []); await page.close();
  }
});
