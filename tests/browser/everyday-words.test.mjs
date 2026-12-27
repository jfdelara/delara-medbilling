// A search finds a code by the everyday word also where the schedule prints another one, and words that mean the same thing find exactly the same
// codes in the same order: wart, warts, verruca and verrucae (Newfoundland and Labrador prints verruca, the Northwest Territories Verrucae, the
// other regions wart), and HBOT and hyperbaric (Newfoundland's hyperbaric assessments). Runs the app's own search (site/js/search.js) on the region
// lists, indexed as site/js/app.js indexes them. Needs Node 22+; no browser. Alberta's search, which adds the anaesthetists' lists, is checked in a browser.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import vm from 'node:vm';

const SITE = join(import.meta.dirname, '../../site');
const ctx = { window: {} }; vm.runInNewContext(readFileSync(join(SITE, 'js/search.js'), 'utf8'), ctx);
const { Index } = ctx.window.MBSearch;
// the same codes, fields and weights as provCodes() and indexOf() in site/js/app.js
function region(jur) {
  const D = JSON.parse(readFileSync(join(SITE, 'data/prov', jur + '.json'), 'utf8')), by = new Map();
  for (const r of D.rows) { if (!by.has(r.c)) by.set(r.c, []); by.get(r.c).push(r); }
  const docs = [...by].map(([code, rows]) => {
    const cnt = {}; rows.forEach(r => cnt[r.d] = (cnt[r.d] || 0) + 1);
    const ds = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a]);
    return { id: code, fields: { desc: ds.join(' · '), head: [...new Set(rows.map(r => D.secs[r.s] + ' ' + (D.subs[r.h] || '')))].join(' '), notes: '', chap: '' } };
  });
  const index = new Index(docs, { desc: 3, head: 1.1, notes: 0.35, chap: 0.4 }, { phraseField: 'desc' });
  return {
    withWord: word => docs.filter(d => new RegExp('\\b' + word, 'i').test(d.fields.desc + ' ' + d.fields.head)).map(d => d.id),
    find: words => index.search(words, { limit: 60 }).hits.map(h => h.doc.id)
  };
}
const missing = (want, got) => want.filter(c => !got.includes(c));
const SAME = [['wart', 'warts', 'Wart', 'verruca', 'verrucae', 'Verrucas'], ['plantar wart', 'plantar warts', 'plantar verruca', 'plantar verrucae'],
  ['wart removal', 'verruca removal'], ['hbot', 'HBOT', 'hyperbaric'], ['hbot assessment', 'hyperbaric assessment']];

test('words that mean the same thing find the same codes in the same order, in every region', () => {
  for (const jur of ['MB', 'NL', 'SK', 'NT', 'YT']) {
    const r = region(jur);
    for (const [first, ...others] of SAME) for (const words of others) assert.deepEqual(r.find(words), r.find(first), `${jur}: "${words}" and "${first}"`);
  }
});
test('"wart" finds every verruca code of Newfoundland and Labrador', () => {
  const r = region('NL'), want = r.withWord('verruca');
  assert.ok(want.length >= 6, `${want.length} verruca codes`);
  for (const words of ['wart', 'warts', 'plantar wart']) assert.deepEqual(missing(want, r.find(words)), [], words);
});
test('"wart" finds the cryotherapy codes the Northwest Territories print under Verrucae', () => {
  const r = region('NT');
  for (const words of ['wart', 'verruca', 'verrucae']) assert.deepEqual(missing(['GS-032', 'GS-033', 'GS-039', 'GS-040'], r.find(words)), [], words);
});
test('"verruca" and "verrucae" find the wart codes of the regions that print wart', () => {
  for (const jur of ['MB', 'SK', 'YT']) {
    const r = region(jur), want = r.withWord('wart');
    assert.ok(want.length > 0, `${jur}: no wart codes`);
    for (const words of ['verruca', 'verrucae']) assert.deepEqual(missing(want, r.find(words)), [], `${jur}: ${words}`);
  }
});
test('"hyperbaric" and "HBOT" find each other in Newfoundland and Labrador', () => {
  const r = region('NL');
  for (const words of ['hyperbaric', 'hbot']) assert.deepEqual(missing(['54180', '54198', '54199'], r.find(words)), [], words);
});
test('a misspelt verruca is still corrected', () => {
  const r = region('NL'), want = r.withWord('verruca');
  assert.deepEqual(missing(want, r.find('verucca')), []);
});
