// Every search box shows when it should and hides when it should, in every region and Codes tab, on phone and computer screens.
// A box with the hidden attribute (on itself or a parent) must not be drawn, and one without it in the shown tab must be drawn; the
// Bulletins filter shows only where the region has bulletins. Needs Node 22+ and Google Chrome; skipped without Chrome.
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
// iOS changes a word it does not know as soon as a space follows: "on call cardiology" became "on cardiology", and the on-call codes were not found
test('a phone keyboard leaves search words as they are typed', () => {
  for (const file of ['index.html', 'js/app.js']) {
    const fields = readFileSync(join(ROOT, file), 'utf8').match(/<input\b[^>]*type="search"[^>]*>/g);
    assert.ok(fields.length >= 6, file);
    for (const f of fields) assert.match(f, /\bautocorrect="off"/, file);
  }
});
const VIEWS = ['procedures', 'price', 'rules', 'modifiers', 'explanatory', 'icd9', 'bulletins', 'notes', 'resources'];
const BULLETINS = { AB: true, MB: true, SK: true, NL: true, NT: false, YT: false };

for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) test('search boxes show and hide as they should: ' + screen, { skip }, async () => {
  for (const [jur, hasBulletins] of Object.entries(BULLETINS)) {
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', '${jur}')` });
    await page.goto(SITE); await page.waitFor(`document.querySelector('#results .savedh, #results .hit')`); await chrome.sleep(120);
    let views = 0;
    for (const v of VIEWS) {
      if (v !== 'procedures') { await page.eval(`location.hash = '#/${v}'`); await chrome.sleep(250); }
      const st = await page.eval(`(() => ({ on: document.querySelector('section.tab.on')?.id || '', bars: [...document.querySelectorAll('.searchbar')].map(e => ({ id: (e.querySelector('input') || e).id, hidden: !!e.closest('[hidden]'), drawn: e.getClientRects().length > 0, shownTab: !!e.closest('section.tab.on') })) }))()`);
      if (st.on !== 'tab-' + v) continue;   // the region has no such tab
      views++;
      for (const b of st.bars) {
        assert.ok(!(b.hidden && b.drawn), `${jur} ${v}: ${b.id} is hidden but drawn`);
        assert.ok(!(b.shownTab && !b.hidden && !b.drawn), `${jur} ${v}: ${b.id} is not drawn`);
      }
      if (v === 'bulletins') assert.equal(st.bars.find(b => b.id === 'bf').drawn, hasBulletins, `${jur}: the Bulletins filter`);
    }
    assert.ok(views >= 6, `${jur}: only ${views} views`);
    assert.deepEqual(page.errors, [], jur); await page.close();
  }
});
