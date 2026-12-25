// Alberta's diagnosis codes in the app: the heading under each result, and the two codes that Alberta prints without a name, on phone and computer screens.
// Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_alberta_diagnoses.py.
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
async function open(hash, [width, height, mobile], ready) {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB'); localStorage.setItem('mb.skill', 'GP')` });
  await page.goto(SITE + hash); await page.waitFor(ready); await chrome.sleep(120); return page;
}
const done = async (page, what) => {
  assert.ok(await page.eval(() => document.documentElement.scrollWidth <= innerWidth), what + ' fits the screen');
  assert.deepEqual(page.errors, [], what); assert.deepEqual(page.blocked, [], what); await page.close();
};
const SCREENS = { phone: [390, 844, true], laptop: [1280, 800, false] };

for (const [screen, size] of Object.entries(SCREENS)) {
  test('every result stands under its own heading: ' + screen, { skip }, async () => {
    const page = await open('#/icd9', size, `document.querySelector('#results .savedh')`);   // drawn when the lists are loaded; the search box is there from the start
    const find = text => page.eval(`(() => { document.querySelector('#iq').value = ${JSON.stringify(text)}; document.querySelector('#iform').requestSubmit();
      return [...document.querySelectorAll('#icdresults .icdrow')].map(r => [r.dataset.icd, r.querySelector('div').firstElementChild.nextSibling.textContent.trim(), r.querySelector('.small.muted').textContent.trim()]); })()`);
    assert.deepEqual((await find('745.4'))[0], ['745.4', 'Bulbus cordis anomalies and anomalies of cardiac septal closure: Ventricular septal defect', 'Congenital Anomalies']);
    assert.deepEqual((await find('V19.8'))[0], ['V19.8', 'Family history of other conditions: Other condition', 'Persons With Potential Health Hazards Related To Personal And Family History (V10-19)']);
    const v01 = await find('V01');
    assert.deepEqual(v01[0], ['V01', 'No name in Alberta’s list', 'Persons With Potential Health Hazards Related To Communicable Diseases (V01-V07)']);
    assert.equal(v01.find(r => r[0] === 'V01.0')[1], 'Cholera'); assert.equal((await find('302.3'))[0][1], 'No name in Alberta’s list');
    assert.ok((await find('ventricular septal defect')).some(r => r[0] === '745.4' && r[2].startsWith('Congenital Anomalies')));
    await done(page, 'the results');
  });

  test('a code without a name has a page with its own note and searches for its category: ' + screen, { skip }, async () => {
    const page = await open('#/medres/302.3', size, `document.querySelector('#tab-medres .condhead')`);
    const [head, text] = await page.eval(() => [document.querySelector('#tab-medres .condhead').innerText, document.querySelector('#tab-medres').innerText]);
    assert.match(head, /302\.3/); assert.match(head, /No name in Alberta’s list/); assert.match(head, /Excludes: trans-sexualism \(302\.5\)/);
    assert.match(text, /Searches carry only "Sexual deviations and disorders"/); await done(page, 'the page of 302.3');
    const v = await open('#/medres/V01', size, `document.querySelector('#tab-medres .condhead')`);
    assert.match(await v.eval(() => document.querySelector('#tab-medres').innerText), /Searches carry only "Persons With Potential Health Hazards Related To Communicable Diseases"/); await done(v, 'the page of V01');
  });
}
