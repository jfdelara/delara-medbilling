// The fee list and the listings of a code are tables. On a phone their fee column stood beyond the right edge: a fee list without fees, and only a swipe
// showed them. Every fee must be in view as the page opens, at every width and text size, and a listing must show its own conditions.
// The same holds for the rows of the results and of the saved codes, where a fee printed as a sentence ran over the name or past the edge.
// Needs Node 22+ and Google Chrome; skipped without Chrome.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const read = p => JSON.parse(readFileSync(join(ROOT, 'data', p), 'utf8'));
const REGIONS = read('prov/index.json').list.filter(j => j.status === 'live').map(j => j.id);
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
const PHONE = [[320], [320, 1.4], [390], [768], [768, 1.4]], LAPTOP = [[1024], [1024, 1.4], [1280]];   // widths, and the largest text size
const PLACES = [['on phones and tablets', PHONE, true], ['on laptops', LAPTOP, false]];
async function open(jur, hash, ready, mobile, saved = []) {
  const page = await chrome.newPage({ width: mobile ? 390 : 1280, height: 800, mobile, timezone: 'America/Edmonton', route,
    initScript: `localStorage.setItem('mb.jur', '${jur}'); if (${saved.length}) localStorage.setItem('mb.favs', ${JSON.stringify(JSON.stringify(saved.map(c => 'H:' + (jur === 'AB' ? '' : jur + '|') + c)))})` });
  await page.goto(SITE + hash); await page.waitFor(ready); return page;
}
const fit = async (page, [width, text = 1]) => { await page.resize(width, 800); await page.eval(`(() => { const s = document.querySelector('#spSize'); s.value = ${text === 1} ? 2 : s.max; s.dispatchEvent(new Event('input', { bubbles: true })); })()`); await chrome.sleep(80); };
// Of every row: what it says, and whether its fee is inside the table's place, apart from the code or name beside it, with no amount broken over two lines.
const measure = page => page.eval(() => {
  const box = [...document.querySelectorAll('.tablewrap')].find(t => t.querySelector('td.fee') && t.getClientRects().length), B = box.getBoundingClientRect();
  const lines = (node, from, to) => { const r = document.createRange(); r.setStart(node, from); r.setEnd(node, to); return new Set([...r.getClientRects()].map(q => Math.round(q.top))).size; };
  return { page: document.documentElement.scrollWidth <= innerWidth, columns: getComputedStyle(box.querySelector('thead')).display !== 'none', rows: [...box.querySelectorAll('tbody tr')].map(tr => {
    const fee = tr.querySelector('td.fee'), r = document.createRange(); r.selectNodeContents(fee); const F = r.getBoundingClientRect();
    const first = tr.querySelector('a.code') || tr.firstElementChild, A = first.getBoundingClientRect(), w = document.createTreeWalker(fee, NodeFilter.SHOW_TEXT); let whole = true;
    while (w.nextNode()) for (const m of w.currentNode.data.matchAll(/\$[\d,.]+/g)) if (lines(w.currentNode, m.index, m.index + m[0].length) > 1) whole = false;
    return { first: first.textContent.trim(), fee: fee.textContent.replace(/\u00a0/g, ' ').trim(), text: tr.textContent, whole, inside: F.width > 0 && F.left >= B.left - 1 && F.right <= B.right + 1,
      apart: F.left >= A.right - 1 || F.right <= A.left + 1 || F.top >= A.bottom - 1 || F.bottom <= A.top + 1 };
  }) };
});
const good = (m, where) => { assert.ok(m.rows.length, where); assert.ok(m.page, where + ': the page is wider than the screen');
  for (const r of m.rows) { assert.ok(r.fee, `${where} ${r.first}: no fee`); assert.ok(r.inside, `${where} ${r.first}: the fee "${r.fee}" is out of view`); assert.ok(r.apart, `${where} ${r.first}: the fee lies over the code`); assert.ok(r.whole, `${where} ${r.first}: "${r.fee}" is broken`); } };

// The codes that are hardest to fit: the most listings, the longest fee, the longest name of a section
const listed = jur => { if (jur === 'AB') return []; const by = new Map(); for (const r of read(`prov/${jur}.json`).rows) by.set(r.c, [...(by.get(r.c) || []), r]); return [...by].filter(([, rs]) => rs.length > 1); };
const hardest = jur => { const codes = listed(jur), d = codes.length && read(`prov/${jur}.json`), len = x => String(x && x.n || x || '').length;
  const most = f => [...codes].sort((a, b) => f(b[1]) - f(a[1]))[0][0], fee = r => (r.pro != null ? 40 : 0) + (r.au != null ? 10 : 0) + len(r.fx) + len(r.t);
  return codes.length ? [...new Set([most(rs => rs.length), most(rs => Math.max(...rs.map(fee))), most(rs => Math.max(...rs.map(r => len(d.secs[r.s]) + len(d.subs[r.h]))))])] : []; };

for (const jur of REGIONS) for (const [where, screens, mobile] of PLACES) test(`${jur}: every fee of the fee list and of a code's listings is in view ${where}`, { skip }, async () => {
  const page = await open(jur, '#/price', `document.querySelector('#pricelist td.fee')`, mobile);
  for (const x of screens) { await fit(page, x); good(await measure(page), `fee list, ${x}`); }
  for (const code of hardest(jur)) {
    await page.eval(`location.hash = '#/code/' + ${JSON.stringify(encodeURIComponent(code))}`); await page.waitFor(`document.querySelector('#detail table') && document.querySelector('#detail .code').textContent.trim() === ${JSON.stringify(code)}`);
    await page.eval(`document.querySelectorAll('#detail details').forEach(d => { d.open = true; })`);
    for (const x of screens) { await fit(page, x); const m = await measure(page); good(m, `${code}, ${x}`); assert.equal(m.rows.length, listed(jur).find(c => c[0] === code)[1].length, code); }
  }
  assert.deepEqual(page.errors, []); await page.close();
});

// Of every row of the results or the saved codes: is the fee inside the row, and apart from the code, the name and the buttons
const rowFees = page => page.eval(() => [...document.querySelectorAll('#results .hit')].filter(h => h.offsetHeight && h.querySelector('.fee')).map(h => {
  const lines = e => { const r = document.createRange(); r.selectNodeContents(e); return [...r.getClientRects()]; }, H = h.getBoundingClientRect(), fee = h.querySelector('.fee'), F = lines(fee);
  const beside = [...h.querySelectorAll('.code,.hshort,.cdesc')].flatMap(lines).concat([...h.querySelectorAll('.star,.rowmenu')].map(e => e.getBoundingClientRect()));
  return { code: h.querySelector('.code').textContent.trim(), fee: fee.textContent.trim(), inside: F.length > 0 && F.every(f => f.left >= H.left - 1 && f.right <= Math.min(H.right, innerWidth) + 1),
    apart: !beside.some(q => F.some(f => q.right > f.left + 1 && f.right > q.left + 1 && q.bottom > f.top + 2 && f.bottom > q.top + 2)) };
}));
// The codes with the longest fees (sentences; "IC" and "BR" are written in full; the professional and the technical part), and among them those whose name has the longest word
const wordy = jur => { if (jur === 'AB') return read('codes.json').filter(c => c.base == null).slice(0, 3).map(c => c.display || c.code);
  const fee = r => typeof r.f === 'string' ? (/^[A-Z]{2}$/.test(r.f) ? 30 : r.f.length) : r.pro != null && r.tec != null ? 24 : 8, word = r => Math.max(...String(r.d || '').split(/[\s,;(]+/).slice(0, 3).map(w => w.length)), by = new Map();
  for (const r of read(`prov/${jur}.json`).rows) { const v = fee(r) * 100 + word(r); if (!(by.get(r.c) > v)) by.set(r.c, v); } return [...by].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([c]) => c); };

for (const jur of REGIONS) test(`${jur}: a fee in words stays beside or below the name, in the results and among the saved codes`, { skip }, async () => {
  const codes = wordy(jur), ok = (rs, where) => rs.forEach(r => { assert.ok(r.inside, `${where} ${r.code}: the fee "${r.fee}" is out of view`); assert.ok(r.apart, `${where} ${r.code}: the fee "${r.fee}" lies over something else`); });
  for (const [, screens, mobile] of PLACES) {
    const page = await open(jur, '', `document.querySelectorAll('#results .hit .fee').length >= ${codes.length}`, mobile, codes);
    for (const x of screens) { await fit(page, x); const rs = await rowFees(page); assert.equal(rs.length, codes.length); ok(rs, `saved, ${x}`); }
    for (const code of codes) {
      await page.eval(`(() => { const q = document.querySelector('#q'); q.value = ${JSON.stringify(code)}; q.form.requestSubmit(); })()`);
      await page.waitFor(`document.querySelector('#results .hit:not(.compact) .code')?.textContent.replace(/\\s/g, '') === ${JSON.stringify(code.replace(/\s/g, ''))}`);
      for (const x of screens) { await fit(page, x); ok((await rowFees(page)).slice(0, 1), `results, ${x}`); }
    }
    assert.deepEqual(page.errors, []); await page.close();
  }
});

test('a listing shows its own conditions, once', { skip }, async () => {
  // Saskatchewan's laboratory services: list 1 and list 2 have other amounts and may be billed by other people
  const notes = read('prov/SK.json').meta.notes, bare = i => notes[i].replace(/[\s.]+$/, ''), two = listed('SK').filter(([, rs]) => rs.length === 2 && rs.every(r => r.mt) && rs[0].mt.join() !== rs[1].mt.join()); assert.ok(two.length);
  for (const mobile of [true, false]) for (const [code, rs] of two.slice(0, 2)) {
    const page = await open('SK', '#/code/' + code, `document.querySelector('#detail table')`, mobile), text = await page.eval(`document.querySelector('#detail').textContent`);
    for (const t of new Set(rs.flatMap(r => [...r.mt, ...(r.nt || [])]).map(bare))) assert.equal(text.split(t).length - 1, 1, `${code}: ${t.slice(0, 60)}`);
    const own = bare(rs[1].mt.find(i => !rs[0].mt.includes(i))); assert.ok((await page.eval(`document.querySelectorAll('#detail .listings tbody tr')[1].textContent`)).includes(own), code); await page.close();
  }
});

test("the assistant's fee is written as money, and listings with other units show their own", { skip }, async () => {
  // Newfoundland prints a fee for the surgical assistant (64.80) beside the anaesthesiologist's units (7): "Assist 64.8" read like units, too
  const row = read('prov/NL.json').rows.find(r => typeof r.as === 'number' && r.an && /\.\d$/.test(r.as)); assert.ok(row);
  for (const mobile of [true, false]) {
    const nl = await open('NL', '#/code/' + row.c, `document.querySelector('#detail .fee')`, mobile), text = await nl.eval(`document.querySelector('#detail').textContent`);
    assert.ok(text.includes(`Assist $${row.as.toFixed(2)}`), `${row.c}: ${row.as}`); assert.ok(text.includes('units ' + row.an)); assert.deepEqual(nl.errors, []); await nl.close();
    // Yukon lists a code under two specialties with other anaesthetic units
    const [code, rs] = listed('YT').find(([, rs]) => rs.length === 2 && rs[0].an && rs[1].an && rs[0].an !== rs[1].an), yt = await open('YT', '#/code/' + code, `document.querySelector('#detail table')`, mobile);
    const said = await yt.eval(`[...document.querySelectorAll('#detail .listings tbody tr')].map(tr => tr.textContent)`); rs.forEach((r, i) => assert.ok(said[i].includes('Code ' + r.an), `${code}: ${said[i]}`)); await yt.close();
  }
});

test('columns come and go with the room there is', { skip }, async () => {
  const page = await open('MB', '#/price', `document.querySelector('#pricelist td.fee')`, false);
  for (const [x, columns] of [[[1000], true], [[600], false], [[1000], true], [[1000, 1.4], false], [[1000], true]]) { await fit(page, x); assert.equal((await measure(page)).columns, columns, String(x)); }
  await page.close();
});
