// Alberta's schedules of anaesthetic rates (dentistry, podiatry, podiatric surgery) in the app: whose fee it is, the amount by time, the documents, and their place in the search.
// Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in tests/pipeline/test_alberta_anaesthetic.py.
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
async function open(hash, [width, height, mobile], skill, ready) {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB'); localStorage.setItem('mb.skill', '${skill}')` });
  await page.goto(SITE + hash); await page.waitFor(ready); await chrome.sleep(120); return page;
}
const done = async (page, what) => {
  assert.ok(await page.eval(() => document.documentElement.scrollWidth <= innerWidth), what + ' fits the screen');
  assert.deepEqual(page.errors, [], what); assert.deepEqual(page.blocked, [], what); await page.close();
};
const SCREENS = { phone: [390, 844, true], laptop: [1280, 800, false] };
const SOURCES = Object.fromEntries(JSON.parse(readFileSync(join(ROOT, 'data/meta.json'))).sources.map(s => [s.key, s.url]));
const same = s => s.replace(/\s+/g, ' ');

for (const [screen, size] of Object.entries(SCREENS)) {
  const card = async code => {
    const page = await open('#/code/' + code, size, 'ANES', `document.querySelector('#detail h2') && document.querySelector('#detail .codebig')`);
    const [text, links] = await page.eval(() => [document.querySelector('#detail').innerText, [...document.querySelectorAll('#detail a[href*=".pdf"]')].map(a => a.href)]);
    await done(page, 'the page of ' + code); return [same(text), links];
  };

  test('the page of a code says whose fee it is and what time is paid: ' + screen, { skip }, async () => {
    const [arch, links] = await card('36.6A');
    assert.match(arch, /Anaesthetic for dentistry: /); assert.match(arch, /Anaesthetist’s fee/); assert.match(arch, /\$291\.06/);
    assert.match(arch, /Paid to the physician who gives the anaesthetic when a dentist or oral surgeon operates/);
    assert.match(arch, /\$22\.96 for each 5 minutes \(modifier 2ANES\), instead of the amount for the procedure, when several procedures share one anaesthetic\. GR 12\.5\.3/);
    assert.doesNotMatch(arch, /Schedule fee|Schedule base|\bbase \$/);
    for (const part of ['price', 'procedure']) assert.ok(links.some(l => l.startsWith(SOURCES['anaes_dental_' + part] + '#page=')), 'the ' + part + ' list of the dental schedule');
    const [unlisted] = await card('99.09S'); assert.match(unlisted, /By time/); assert.match(unlisted, /for each 5 minutes \(modifier (?:ANEST|2ANES)\)\. An unlisted procedure .* is claimed by time\. GR 12\.5\.1/);
    const [cast, more] = await card('07.53PD'); assert.match(cast, /By time/); assert.match(cast, /\$19\.13 for each 5 minutes \(modifier ANEST\)\. The list has no amount for this procedure\. GR 12\.5\.2/);
    assert.match(cast, /when a podiatric surgeon operates/); assert.ok(more.some(l => l.startsWith(SOURCES.anaes_podiatric_procedure + '#page=')));
  });

  test('the search puts them after the physicians’ own codes unless the words ask for them: ' + screen, { skip }, async () => {
    const find = async (skill, words) => {
      const page = await open('#/', size, skill, `document.querySelector('#results .savedh')`); await page.waitFor(`document.querySelector('#q')`);
      const rows = await page.eval(`(async () => { const q = document.querySelector('#q'); q.value = ${JSON.stringify(words)}; q.form.requestSubmit(); await new Promise(r => setTimeout(r, 400));
        return [...document.querySelectorAll('#results .hit')].map(h => [h.querySelector('.code').textContent.trim(), h.querySelector('.hshort').textContent.trim(), h.querySelector('.fee').textContent.trim()]); })()`);
      await done(page, words + ' for ' + skill); return rows;
    };
    const list = rows => rows.filter(r => /^Anaesthetic for /.test(r[1])).map(r => r[0]);
    const first = (rows, n) => rows.slice(0, n).map(r => r[0]);
    const gp = await find('GP', 'bunionectomy'); assert.deepEqual(first(gp, 3), ['89.42A', '89.41B', '89.41A']);
    assert.deepEqual(list(gp), first(gp.slice(-3), 3), 'after all of the physicians’ codes, at most three');
    assert.deepEqual(first(await find('GP', 'dental extraction'), 2), ['35.0 A', '35.0 DA']); assert.deepEqual(list(await find('GP', 'spinal anaesthetic')), [], 'an epidural is not a dentist’s operation');
    assert.deepEqual(list(await find('ORTH', 'bunionectomy')), [], 'a surgeon doesn’t see an anaesthetist’s fee'); assert.equal(list(await find('ORTH', 'podiatry anaesthetic bunionectomy')).length, 5, 'unless the words ask for it');
    assert.deepEqual(first(await find('ANES', 'dental extraction'), 2), ['35.0 DA', '35.0 A']); const an = await find('ANES', 'bunionectomy'); assert.deepEqual(first(an, 5), ['89.42A', '89.41B', '89.41A', '89.42AA', '89.42PA']);
    for (const r of an.filter(r => /^Anaesthetic/.test(r[1]))) assert.match(r[2], /^\$\d/); assert.deepEqual((await find('ANES', '99.09S')).map(r => [r[0], r[2]]), [['99.09S', 'By time']]);
    assert.deepEqual((await find('ANES', '36.6A')).map(r => [r[0].replace(' ', ''), r[2]]), [['36.6A', '$291.06']]);
  });

  test('the table of codes: ' + screen, { skip }, async () => {
    const page = await open('#/price', size, 'GP', `document.querySelector('#pricelist table')`);
    const rows = await page.eval(`(async () => { const f = document.querySelector('#pf'); f.value = 'podiatric surgery'; f.dispatchEvent(new Event('input', { bubbles: true })); await new Promise(r => setTimeout(r, 500));
      return [...document.querySelectorAll('#pricelist tbody tr')].map(r => [...r.children].map(c => c.textContent.trim())); })()`);
    const by = Object.fromEntries(rows.map(r => [r[0].replace(/[^\d.A-Z ]/g, '').trim(), r]));
    assert.equal(by['91.36PA'][3], '$191.51'); assert.equal(by['07.53PD'][3], 'By time'); assert.match(by['91.36PA'][1], /^Anaesthetic for podiatric surgery: /);
    assert.deepEqual(page.errors, []); await page.close();
  });
}
