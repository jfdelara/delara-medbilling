// The fee list and the listings of a code are tables. On a phone their fee column stood beyond the right edge: a fee list without fees, and only a swipe
// showed them. Every fee must be in view as the page opens, at every width and text size, and a listing must show its own conditions.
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
async function open(jur, hash, ready, mobile) {
  const page = await chrome.newPage({ width: mobile ? 390 : 1280, height: 800, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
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

test('a listing shows its own conditions, once', { skip }, async () => {
  // Saskatchewan's laboratory services: list 1 and list 2 have other amounts and may be billed by other people
  const notes = read('prov/SK.json').meta.notes, bare = i => notes[i].replace(/[\s.]+$/, ''), two = listed('SK').filter(([, rs]) => rs.length === 2 && rs.every(r => r.mt) && rs[0].mt.join() !== rs[1].mt.join()); assert.ok(two.length);
  for (const mobile of [true, false]) for (const [code, rs] of two.slice(0, 2)) {
    const page = await open('SK', '#/code/' + code, `document.querySelector('#detail table')`, mobile), text = await page.eval(`document.querySelector('#detail').textContent`);
    for (const t of new Set(rs.flatMap(r => [...r.mt, ...(r.nt || [])]).map(bare))) assert.equal(text.split(t).length - 1, 1, `${code}: ${t.slice(0, 60)}`);
    const own = bare(rs[1].mt.find(i => !rs[0].mt.includes(i))); assert.ok((await page.eval(`document.querySelectorAll('#detail .listings tbody tr')[1].textContent`)).includes(own), code); await page.close();
  }
});

test('columns come and go with the room there is', { skip }, async () => {
  const page = await open('MB', '#/price', `document.querySelector('#pricelist td.fee')`, false);
  for (const [x, columns] of [[[1000], true], [[600], false], [[1000], true], [[1000, 1.4], false], [[1000], true]]) { await fit(page, x); assert.equal((await measure(page)).columns, columns, String(x)); }
  await page.close();
});
