// The Bulletins and Explanatory tabs in every region, on phone and computer screens: node --test tests/browser/*.test.mjs
// Needs Node 22+ and Google Chrome; skipped without Chrome. The data behind them is tested in tests/pipeline/test_region_bulletins.py.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { findChrome, launch } from './chrome.mjs';

const ROOT = join(import.meta.dirname, '../../site'), SITE = 'https://feedesk.test/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const read = f => JSON.parse(readFileSync(join(ROOT, 'data', f), 'utf8'));
const skip = findChrome() ? false : 'Chrome is not installed';
let chrome;
before(async () => { if (!skip) chrome = await launch(); });
after(async () => { await chrome?.close(); });

const route = missing => async url => {
  const u = new URL(url); if (u.origin + '/' !== SITE) return null;
  let file = join(ROOT, decodeURIComponent(u.pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) || u.pathname.endsWith('/sw.js') || (missing && missing.test(u.pathname))) return { status: 404, body: '' };
  return { type: TYPES[extname(file)], body: readFileSync(file) };
};
const PHONE = [390, 844, true], LAPTOP = [1280, 800, false];
async function open(jur, hash, [width, height, mobile] = PHONE, missing) {
  const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route: route(missing), initScript: `localStorage.setItem('mb.jur', '${jur}')` });
  await page.goto(SITE + hash); await page.waitFor(`document.querySelector('#results .savedh, #results .soon')`); await chrome.sleep(120);
  return page;
}
const tabs = page => page.eval(() => [...document.querySelectorAll('#codesPick button[data-tab]')].filter(b => getComputedStyle(b).display !== 'none').map(b => b.dataset.tab));
const fine = (page, what) => { assert.deepEqual(page.errors, [], what); assert.deepEqual(page.blocked, [], what); };
const fits = page => page.eval(() => ({ page: document.documentElement.scrollWidth <= innerWidth, out: [...document.querySelectorAll('section.tab.on .card, section.tab.on .bul, section.tab.on .rule, section.tab.on li')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 1).length }));
const type = (page, box, text) => page.eval(`(() => { const e = document.querySelector('${box}'); e.value = ${JSON.stringify(text)}; e.dispatchEvent(new Event('input', { bubbles: true })); })()`).then(() => chrome.sleep(260));
const search = (page, text) => page.eval(`(() => { const e = document.querySelector('#q'); e.value = ${JSON.stringify(text)}; e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return document.querySelector('#results').innerText; })()`);

test('each region shows the tabs its health authority has documents for', { skip }, async () => {
  const want = { AB: [1, 1], MB: [1, 1], SK: [1, 1], NL: [1, 0], NT: [1, 0], YT: [1, 0], NU: [0, 0] };
  for (const [jur, [bull, expl]] of Object.entries(want)) {
    const page = await open(jur, ''), t = await tabs(page);
    assert.equal(t.includes('bulletins'), !!bull, `${jur}: Bulletins`); assert.equal(t.includes('explanatory'), !!expl, `${jur}: Explanatory`); fine(page, jur); await page.close();
  }
});

for (const [screen, size] of Object.entries({ phone: PHONE, laptop: LAPTOP })) test('bulletins and explanations are listed and fit the screen: ' + screen, { skip }, async () => {
  for (const jur of ['MB', 'SK', 'NL', 'NT', 'YT']) {
    const D = read(`bull/${jur}.json`), page = await open(jur, '#/bulletins', size);
    const m = await page.eval(() => ({ n: document.querySelectorAll('#bulletins .bul').length, links: [...document.querySelectorAll('#bulletins a[target]')].map(a => [a.href, a.rel]), more: !!document.querySelector('[data-bullall]'), text: document.querySelector('#bulletins').innerText }));
    assert.equal(m.n, Math.min(40, D.items.length), jur); assert.equal(m.more, D.items.length > 40, jur); assert.ok(m.text.includes(D.meta.publisher), jur);
    for (const [href, rel] of m.links) { assert.match(href, /^https:\/\//); assert.match(rel, /noopener/); }
    assert.deepEqual(await fits(page), { page: true, out: 0 }, jur);
    if (m.more) { await page.eval(`document.querySelector('[data-bullall]').click()`); assert.equal(await page.eval(`document.querySelectorAll('#bulletins .bul').length`), D.items.length, jur); }
    if (D.items.length) { await type(page, '#bf', 'qqqq'); assert.match(await page.eval(`document.querySelector('#bulletins').innerText`), /No bulletin matches/, jur); }
    fine(page, jur); await page.close();
  }
  for (const jur of ['MB', 'SK']) {
    const E = read(`expl/${jur}.json`), page = await open(jur, '#/explanatory', size), e = E.items[5];
    assert.equal(await page.eval(`document.querySelectorAll('#explanatory .rule').length`), E.items.length, jur); assert.deepEqual(await fits(page), { page: true, out: 0 }, jur);
    await type(page, '#ef', e.c); assert.equal(await page.eval(`document.querySelector('#explanatory .rule .code').textContent`), e.c, jur); fine(page, jur); await page.close();
  }
});

test('what the newest edition changed is shown first, and links to the codes', { skip }, async () => {
  const C = read('changes.json');
  for (const jur of Object.keys(C).filter(k => k !== 'note')) for (const size of [PHONE, LAPTOP]) {
    const e = C[jur][0], page = await open(jur, '#/bulletins', size);
    const card = await page.eval(() => { const c = document.querySelector('#bulletins').firstElementChild; return { cls: c.className, text: c.innerText, codes: [...c.querySelectorAll('a[href^="#/code/"]')].map(a => a.textContent) }; });
    assert.match(card.cls, /editions/, jur); for (const [c] of [...e.added, ...e.removed]) assert.ok(card.text.includes(c), `${jur} ${c}`);
    assert.deepEqual(card.codes.sort(), e.added.map(a => a[0]).sort(), jur); assert.deepEqual(await fits(page), { page: true, out: 0 }, jur);
    if (e.added.length) {                                                                         // Manitoba's edition of January 1, 2027 brought no new code
      await page.eval(`location.hash = '#/code/${e.added[0][0]}'`); await page.waitFor(`document.querySelector('#detail .codebig')`);
      assert.match(await page.eval(`document.querySelector('#detail .row1').innerText`), /New \d/, jur);
    }
    fine(page, jur); await page.close();
  }
});

test('searching for a removed code says that it was removed, with the official document', { skip }, async () => {
  for (const [jur, code, doc] of [['AB', '03.05JA', /open\.alberta\.ca/], ['SK', '162A', /publications\.saskatchewan\.ca/], ['SK', '811D', /publications\.saskatchewan\.ca/]]) {
    const page = await open(jur, ''), text = await search(page, code);
    assert.match(text, new RegExp(code + '\\s+Removed')); assert.match(await page.eval(`document.querySelector('#results .card a').href`), doc);
    assert.doesNotMatch(await search(page, jur === 'AB' ? '03.05JX' : '814D'), /Removed/); fine(page, jur); await page.close();
  }
});

test('a fee code names the bulletins that mention it', { skip }, async () => {
  const page = await open('SK', '#/code/814D'); await page.waitFor(`document.querySelector('#detail .chg')`);
  const m = await page.eval(() => { const d = document.querySelector('#detail .chg'); d.open = true; return { text: d.innerText, href: d.querySelector('a').href }; });
  assert.match(m.text, /Bulletins naming this code/); assert.match(m.text, /Newsletter No\. 65/); assert.match(m.href, /#page=\d+$/); fine(page, 'SK'); await page.close();
});

test('the app still opens when the new files cannot be loaded', { skip }, async () => {
  for (const jur of ['AB', 'SK']) {
    const page = await open(jur, '', PHONE, /data\/(bull\/|expl\/|changes)/), t = await tabs(page);
    assert.equal(t.includes('explanatory'), jur === 'AB', jur); assert.match(await search(page, jur === 'AB' ? '03.03A' : '5B'), /\$/, jur); assert.deepEqual(page.errors, [], jur); await page.close();
  }
});
