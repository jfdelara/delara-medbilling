// On a phone an open code covers the result list. A new search must then show its results, not leave the old code and its fee on the screen; on a wide
// screen the first result opens beside the list. Every row in the list needs a name of its own, also where the schedule prints "- blowout fracture or
// floor", "On-call, Janeway Cardiology, per hour" or "Consultation" for every place (Newfoundland and Labrador). Needs Node 22+ and Google Chrome; skipped without Chrome.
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
async function open(jur, width, height, mobile) {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
  await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`); await chrome.sleep(150);
  page.search = async text => {
    await page.eval(`(() => { const q = document.querySelector('#q'); q.focus(); q.value = ${JSON.stringify(text)}; q.dispatchEvent(new Event('input', { bubbles: true }));
      q.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); })()`);
    await chrome.sleep(250);
  };
  page.state = () => page.eval(`(() => { const seen = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
    return { list: seen('#results .hit'), first: document.querySelector('#results .hit .code')?.textContent || '', code: seen('#detail .codebig') ? document.querySelector('#detail .codebig').textContent : '', hash: location.hash }; })()`);
  page.tapFirst = async () => { await page.eval(`document.querySelector('#results .hit').click()`); await chrome.sleep(250); };
  return page;
}
const SEARCHES = { AB: ['consultation', '03.04A'], NL: ['on call cardiology', '611030'] };

for (const [jur, [words, code]] of Object.entries(SEARCHES)) {
  test(`${jur}: on a phone a new search replaces the open code with the results`, { skip }, async () => {
    const page = await open(jur, 390, 844, true);
    await page.search(words); await page.tapFirst();
    const opened = await page.state(); assert.ok(opened.code && !opened.list, 'the open code covers the list');
    await page.search(code); assert.deepEqual(await page.state(), { list: true, first: code, code: '', hash: '' });
    await page.tapFirst(); assert.equal((await page.state()).code, code);
    assert.deepEqual(page.errors, []); await page.close();
  });
  test(`${jur}: on a wide screen a new search opens its first result beside the list`, { skip }, async () => {
    const page = await open(jur, 1280, 800, false);
    await page.search(words); await page.tapFirst(); const st = await page.state(); assert.ok(st.list && st.code === st.first);
    await page.search(code); assert.deepEqual(await page.state(), { list: true, first: code, code, hash: '#/code/' + code });
    assert.deepEqual(page.errors, []); await page.close();
  });
}
test('Newfoundland: every row of a result list has a name of its own', { skip }, async () => {
  const page = await open('NL', 390, 844, true);
  const names = async text => { await page.search(text); return page.eval(`[...document.querySelectorAll('#results .hit .hshort')].map(e => e.textContent)`); };
  const calls = await names('on call cardiology'); assert.equal(calls.length, 10); assert.equal(new Set(calls).size, 10, calls.join(' | '));
  assert.ok(calls.includes('On-call Janeway Cardiology') && calls.includes('On-call Provincial Cardiac Echographers Daily Call Back'), calls.join(' | '));
  for (const text of ['fracture', 'office hours', '517', '927', 'biopsy']) { const list = await names(text); assert.ok(list.length > 3 && list.every(n => /^[\p{L}\d(“]/u.test(n)), `${text}: ${list.join(' | ')}`); }
  assert.deepEqual(await names('92406'), ['Orbit, Open reduction rim/wall fracture, blowout fracture or floor']);
  for (const [code, name] of [['101', 'Consultation · Office'], ['201', 'Consultation · Home'], ['301', 'Consultation · Hospital In-Patient'], ['401', 'Consultation · Hospital Out-Patient and Emergency']])
    assert.deepEqual(await names(code), [name], 'the schedule prints the same name for every place');
  assert.deepEqual(page.errors, []); await page.close();
});
