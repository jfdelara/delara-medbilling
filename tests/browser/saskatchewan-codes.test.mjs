// Saskatchewan's codes in the app: the amount for each kind of physician, where the code stands in the schedule, the conditions printed with it and the rules
// printed above its group, on phone and computer screens. Needs Node 22+ and Google Chrome; skipped without Chrome. The data is tested in
// tests/pipeline/test_saskatchewan.py and test_saskatchewan_rules.py.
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
const WANT = {
  '507M': [/Section M – Orthopedic Surgery › Virtual Care Services/, /\$51\.30/, /Printed with this code: a\) history review; b\) functional enquiry;/],
  '14V': [/› List 1 – Classification: Diagnostic/, /\$6\.00/, /Category I licence/, /All listings \(2\)/],
  '971L': [/marked @/, /@ Entitlement to bill 971L is limited to physicians with advanced fellowship training/],
  '62E': [/\$128\.30/, /See 63B/],
  '895A': [/15% of applicable fee/, /Conditions printed with this code/],
  '401H': [/CRITICAL CARE \(Intensive Care Area\) -- Day 2/, /Printed as “Day 2 -- per diem”/, /\$179\.00/],
  '126P': [/Hysterectomy -- laparoscopic or laparoscopic assisted/, /\$1,100\.00/],
};
const RULES = {                                                                                  // each text is a paragraph of its own
  '27K': [/Conditions printed with this code\s+Under “Hospital Care – Payable on the day of admission”: Hospital care is billable by the physician responsible[^\n]+\n+Under “[^”]+”: Post-operative hospital care is included in the surgical fee/],
  '502H': [/\n1?[^\n]*A\. Low Complexity: [^\n]+ B\. Medium Complexity: [^\n]+ C\. High Complexity: /, /\n[^\n]*7\. EXTREMITY SURGERY Low Complexity: /],
  '453L': [/\(Considered an inclusion when performed same day as 448L or 408L\)\.\s+Under “Endoscopy”: 1\. Base fees include/],
  '8K': [/\*\* For the purposes of billing, 8K and 14K are billable on the date that the approval is granted/],
  '262L': [/Printed with this code: Under “Hernia Repairs”: Herniotomy with orchidopexy, only the larger fee is paid\./],
};
for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) test('a code shows its amount, its place in the schedule and its conditions: ' + screen, { skip }, async () => {
  for (const [code, want] of Object.entries(WANT)) {
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'SK')` });
    await page.goto(SITE + '#/code/' + code); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
    const text = await page.eval(() => document.querySelector('#detail').innerText);
    for (const w of want) assert.match(text, w, code);
    assert.ok(!text.includes('undefined'), code);
    assert.ok(await page.eval(() => document.documentElement.scrollWidth <= innerWidth), code + ' fits the screen');
    assert.deepEqual(page.errors, [], code); await page.close();
  }
});
for (const [screen, [width, height, mobile]] of Object.entries({ phone: [390, 844, true], laptop: [1280, 800, false] })) test('a code says the rules that are printed above and below its group: ' + screen, { skip }, async () => {
  for (const [code, want] of Object.entries(RULES)) {
    const page = await chrome.newPage({ width, height, mobile, timezone: 'America/Edmonton', route, initScript: `localStorage.setItem('mb.jur', 'SK')` });
    await page.goto(SITE + '#/code/' + code); await page.waitFor(`document.querySelector('#detail .codebig')`); await chrome.sleep(120);
    const text = await page.eval(() => { for (const d of document.querySelectorAll('#detail details')) d.open = true; return document.querySelector('#detail').innerText; });
    for (const w of want) assert.match(text, w, code);
    assert.ok(await page.eval(() => document.documentElement.scrollWidth <= innerWidth), code + ' fits the screen');
    assert.deepEqual(page.errors, [], code); await page.close();
  }
});
