// Alberta prints the names of its modifiers in capitals. The app shows them in small letters, and took the capitals of abbreviations away too:
// "Cardiology hd1", "Anesthetist trc", "Bmi". Needs Node 22+ and Google Chrome; skipped without Chrome.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const LIST = JSON.parse(readFileSync(join(ROOT, 'data/modifier-search.json'), 'utf8'));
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

for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) {
  test(`every modifier is listed, and abbreviations in its name are in capitals: ${screen}`, { skip }, async () => {
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB')` });
    await page.goto(SITE + '#/modifiers'); await page.waitFor(`document.querySelector('#modifiers .modrow')`);
    await page.eval(() => document.querySelector('#modifiers [data-mk="all"], #modifiers [data-mk=""]')?.click()); await chrome.sleep(150);
    const [rows, heads, fits] = await page.eval(() => [[...document.querySelectorAll('#modifiers .modrow')].map(r => [r.dataset.mod, r.querySelector('.mname').textContent, r.querySelector('.mtype').textContent]),
      [...document.querySelectorAll('#modifiers .mtypehead')].map(h => h.textContent.replace(/\s+/g, ' ').trim()), document.documentElement.scrollWidth <= innerWidth]);
    assert.equal(rows.length, LIST.codes.length); assert.ok(fits);
    const name = Object.fromEntries(rows.map(([code, n]) => [code, n])), words = rows.flatMap(([, n, t]) => [n, t]).concat(heads);
    for (const t of words) assert.doesNotMatch(t, /\b(Bmi|bmi|hd[12]|Hd[12]|trc|ane|anest|anes2|Subd)\b/, t);
    for (const o of LIST.codes) assert.equal(name[o.c].toUpperCase(), LIST.codes.find(x => x.c === o.c && x.n.toUpperCase() === name[o.c].toUpperCase())?.n.toUpperCase(), o.c);   // the same words as Alberta's
    if (name.CARDH1) assert.equal(name.CARDH1, 'Cardiology HD1');
    // the kind of a modifier stands beside its code and does not repeat it
    if (LIST.types.some(t => t.t === 'BMI')) assert.ok(heads.includes('BMI explicit'), heads.join(' | '));
    if (LIST.types.some(t => t.t === 'SUBD')) assert.ok(heads.includes('SUBD Subdivision explicit'));
    assert.deepEqual(page.errors, []); assert.deepEqual(page.blocked, []); await page.close();
  });
}
