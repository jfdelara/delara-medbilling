// The diagnoses suggested on a code's page must have to do with the code. They used to follow single words: a biopsy of a joint lining suggested a heart
// rhythm disorder ("membrane", "excision"), a clavicle a malformed brain ("closed reduction"). Now the usual reason of the procedure comes first, then the
// same part of the body; a test, a premium or an assistant's fee has no diagnosis of its own, and its page says so.
// Needs Node 22+; the pages also need Google Chrome and are skipped without it.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const read = file => readFileSync(join(ROOT, file), 'utf8'), app = read('js/app.js');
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

test('no file of the program looks behind in a search pattern: Safari before iOS 16.4 cannot read such a file at all', () => {
  for (const name of readdirSync(join(ROOT, 'js')).filter(n => n.endsWith('.js'))) assert.doesNotMatch(read('js/' + name), /\(\?<[!=]/, name);
});

test('every diagnosis in the table of usual reasons is in the ICD-9-CM list', () => {
  const list = new Set(JSON.parse(read('data/prov/dx-icd9cm.json')).map(d => d.code));
  const tables = ['REASON', 'REASON_ABOVE'].map(name => app.slice(app.indexOf(`const ${name} = [`)).split('];\n')[0]);
  const lines = tables.join('\n').match(/\['[a-z]*', (?:[A-Z]+|\/(?:[^/\\]|\\.)+\/i?)(?:, '[^']+')+\]/g);
  assert.ok(lines.length > 600, lines.length + ' lines');
  const unknown = lines.flatMap(l => [.../(?:, '[^']+')+\]$/.exec(l)[0].matchAll(/'([^']+)'/g)].map(m => m[1])).filter(code => !list.has(code));
  assert.deepEqual(unknown, []);
});

// what stands first on the page of a code; '' where the page says that the diagnosis follows the reason for the service, the test or the visit
const FIRST = {
  NL: { 91984: '810.00', 92406: '802.6', 97758: '618.4', 92778: '996.66', 98362: '227.3', 95610: '527.5', 94041: '825.35', 54650: 'V04.81', 80014: '650', 81032: '654.50', 84780: '998.11', 98152: '430', 91328: '814.00', 70810: '', 101: '', 652852: '' },
  SK: { '390M': '727.40', '126P': '218.9', '169L': '440.20', '197A': '564.6', '336L': '569.60', '349P': '666.20', '104A': 'V25.12', '242L': '553.29', '149R': '753.3', '261P': '', '279V': '', '60J': '' },
  MB: { 5235: '354.0', '0253': '216.9', 2979: '475', 4507: '619.0', 5101: '331.4', 8576: '250.00', 2310: '745.10', 4434: '233.32', 4822: '650', 4847: '666.10', 3085: '530.4', 7318: '', 7168: '' },
  YT: { 7617: '750.5', 57998: '896.0', 8303: '605', 7667: '569.1', 5240: '821.23', 8307: '607.85', 2196: '996.53', 4108: '650', 4213: 'V25.2', '0119': 'V30.00', 7712: '157.0', '0790': '', 7018: '' }
};
const SCREENS = { phone: [390, 844, true], laptop: [1280, 800, false] };

for (const [jur, codes] of Object.entries(FIRST)) for (const [screen, [width, height, mobile]] of Object.entries(SCREENS)) {
  test(`${jur}: the first suggested diagnosis fits the code: ${screen}`, { skip }, async () => {
    const listed = new Set(JSON.parse(read(`data/prov/${jur}.json`)).rows.map(r => r.c)), names = Object.keys(codes).filter(code => listed.has(code));   // a code may leave the schedule
    assert.ok(names.length > 3, 'codes to look at');
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
    await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`);
    for (const code of names) {
      await page.eval(`location.hash = '#/code/${encodeURIComponent(code)}'`);
      await page.waitFor(`document.querySelector('#detail .codebig')?.textContent.trim() === '${code}' && document.querySelector('#icdsug')?.textContent.trim()`); await chrome.sleep(60);
      const [rows, picked, text, fits] = await page.eval(() => [[...document.querySelectorAll('#icdsug .icdrow')].map(r => r.dataset.icd), document.querySelector('#icdsug .icdrow.picked')?.dataset.icd || '',
        document.querySelector('#icdsug').innerText, document.documentElement.scrollWidth <= innerWidth]);
      assert.equal(rows[0] || '', codes[code], `${jur} ${code}: ${rows.join(', ')}`); if (mobile) assert.equal(picked, codes[code], `${jur} ${code}: the first one is picked`);   // a phone's page picks one for "More about this condition"
      assert.ok(rows.length <= 8 && new Set(rows).size === rows.length && !rows.some(r => r[0] === 'E'), `${jur} ${code}: up to eight, each once, no causes of an injury`);
      if (!rows.length) assert.match(text, /diagnosis follows the (reason|presenting condition)/, `${jur} ${code}`);
      assert.ok(fits, `${jur} ${code} fits the screen`);
    }
    assert.deepEqual(page.errors, []); await page.close();
  });
}

test('Alberta: operations and visits keep their suggestions, and the general services follow the same rule', { skip }, async () => {
  const first = { '91.32A': '815', '03.03A': 'V22.1', '13.72A': '427.3', '13.99B': '585', '01.22A': '562.1' };
  const page = await chrome.newPage({ width: 1280, height: 800, mobile: false, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'AB'); localStorage.setItem('mb.skill', 'OBGY')` });   // a pregnancy beside a visit is for an obstetrician only
  await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`);
  for (const [code, dx] of Object.entries(first)) {
    await page.eval(`location.hash = '#/code/${code}'`); await page.waitFor(`document.querySelector('#detail .codebig')?.textContent.trim() === '${code}' && document.querySelector('#icdsug')?.textContent.trim()`); await chrome.sleep(60);
    assert.equal(await page.eval(() => document.querySelector('#icdsug .icdrow')?.dataset.icd), dx, code);
  }
  assert.deepEqual(page.errors, []); await page.close();
});
