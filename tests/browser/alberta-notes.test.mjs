// Alberta's "Claim notes" tab and the hints on a code page: what the app says in its own words must agree with the governing rules and the notes of the
// price list, which are in the same data. Needs Node 22+ and Google Chrome; skipped without Chrome.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const skip = findChrome() ? false : 'Chrome is not installed';
const data = n => JSON.parse(readFileSync(join(ROOT, 'data', n + '.json')));
const CODE = Object.fromEntries(data('codes').map(c => [c.code, c])), RULE = Object.fromEntries(data('rules').map(r => [r.id, r.text.replace(/\s+/g, ' ')]));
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
const open = async (hash, skill = 'OBGY') => {
  const page = await chrome.newPage({ width: 390, height: 844, mobile: true, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.skill', '${skill}')` });
  await page.goto(SITE + hash); await page.waitFor(`document.querySelector('#notes h3')`); return page;
};

test('the claim notes say what the rules say', { skip }, async () => {
  const page = await open('#/notes'), text = (await page.eval(() => document.querySelector('#notes').textContent)).replace(/\s+/g, ' ');
  // the visits before a delivery stay claimable; only the admission and the hospital visit fall away
  assert.match(RULE['8.1.2'], /within 24 hours of admission, in which case neither a hospital admission \(03\.04C\) nor a hospital visit \(03\.03D\) may be claimed/);
  assert.match(text, /up to and including the day of delivery\. If delivery occurs within 24 h of admission, neither the hospital admission \(03\.04C\) nor a hospital visit \(03\.03D\) may be claimed/);
  assert.match(RULE['8.1.5'], /13\.99F may be claimed as well/); assert.match(text, /may be claimed as well: 13\.99F/);
  assert.match(CODE['03.04B'].notes, /within 90 days of another comprehensive visit or consultation/); assert.match(text, /not within 90 days of another comprehensive visit or consultation/);
  // every modifier that the note of 03.01AA names
  for (const m of CODE['03.01AA'].notes.match(/modifiers ([A-Z, ]+)/)[1].split(', ')) assert.match(text, new RegExp(`with SURT [^(]*\\b${m.trim()}\\b`), m);
  assert.ok(!text.includes('(—)'));      // every code has its amount
  // every code and rule named there exists and can be opened
  const links = await page.eval(() => [...document.querySelectorAll('#notes a[href^="#/"]')].map(a => a.getAttribute('href')));
  for (const l of links) { const [, kind, id] = l.split('/'); assert.ok(kind === 'code' ? CODE[id] : RULE[id], l); }
  assert.ok(links.length > 40); assert.deepEqual(page.errors, []); await page.close();
});

test('the extended consultation is offered only beside the codes it may be claimed with', { skip }, async () => {
  const four = CODE['03.08M'].notes.match(/03\.08[A-Z]+/g); assert.deepEqual(four, ['03.08A', '03.08AZ', '03.08B', '03.08BZ']);
  for (const [skill, code, offered] of [...four.map(c => ['OBGY', c, true]), ['OBGY', '03.08C', false], ['PSYC', '08.19A', false], ['CARD', '03.08A', false]]) {
    const page = await open('#/procedures', skill);
    await page.eval(() => { const q = document.querySelector('#q'); q.value = 'consultation 45 minutes'; q.form.requestSubmit(); }); await page.waitFor(`document.querySelector('#timehint').textContent.includes('45 min')`);
    await page.eval(`location.hash = '#/code/${code}'`); await page.waitFor(`document.querySelector('#detail').innerText.includes('${code}')`); await chrome.sleep(100);
    assert.equal(await page.eval(() => document.querySelector('#detail').textContent.includes('Extended consultation over 30 min')), offered, skill + ' ' + code);
    assert.deepEqual(page.errors, []); await page.close();
  }
});
