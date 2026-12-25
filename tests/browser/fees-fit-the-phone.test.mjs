// A fee can be longer than a phone is wide: Manitoba's imaging codes have two amounts (PRO and TEC), other codes say "Independent consideration" or
// name a percentage of something. All of it must be readable on a code's page, on the smallest phones too. Needs Node 22+ and Google Chrome; skipped without Chrome.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const rows = jur => JSON.parse(readFileSync(join(ROOT, `data/prov/${jur}.json`), 'utf8')).rows;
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
async function fee(jur, code, width) {
  const page = await chrome.newPage({ width, height: 700, mobile: true, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
  await page.goto(SITE + '#/code/' + encodeURIComponent(code)); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
  const m = await page.eval(() => {
    const b = document.querySelector('#detail .pfee .fee.big'), all = document.createRange(); all.selectNodeContents(b);
    const text = all.getBoundingClientRect(), card = b.parentElement.getBoundingClientRect();
    return { text: b.textContent.replace(/\u00a0/g, ' '), inside: text.left >= card.left && text.right <= card.right && b.scrollWidth <= b.clientWidth + 1, page: document.documentElement.scrollWidth <= innerWidth };
  });
  assert.deepEqual(page.errors, [], code); await page.close(); return m;
}
const money = n => '$' + n.toLocaleString('en-CA', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

for (const width of [320, 390]) {
  test(`both fees of an imaging code can be read on a phone ${width} wide`, { skip }, async () => {
    const two = rows('MB').filter(r => typeof r.pro === 'number' && typeof r.tec === 'number' && r.f == null); assert.ok(two.length > 200);
    const longest = [...two].sort((a, b) => (money(b.pro) + money(b.tec)).length - (money(a.pro) + money(a.tec)).length)[0];
    for (const r of [two.find(x => x.c === '7009'), longest]) assert.deepEqual(await fee('MB', r.c, width), { text: `PRO ${money(r.pro)} · TEC ${money(r.tec)}`, inside: true, page: true }, r.c);
  });
  test(`a fee in words can be read on a phone ${width} wide`, { skip }, async () => {
    for (const [jur, code, words] of [['NL', '54254', /^Independent consideration/], ['MB', '5113', /units per 15 minutes$/], ['NT', 'AN-025', /^20% \(of time-based benefits \+ procedural benefits\)$/]]) {
      const m = await fee(jur, code, width); assert.match(m.text, words, code); assert.ok(m.inside && m.page, `${jur} ${code}: "${m.text}" is cut off`);
    }
  });
}
