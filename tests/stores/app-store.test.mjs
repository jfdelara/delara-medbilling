// scripts/stores/app-store.mjs against a stand-in for Apple that runs inside this test: no network, no real key. Run: node --test tests/stores/*.mjs
import { test } from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http'; import crypto from 'node:crypto'; import { spawn } from 'node:child_process';

const { privateKey, publicKey } = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' }), KEY = privateKey.export({ type: 'pkcs8', format: 'pem' });
const SCRIPT = new URL('../../scripts/stores/app-store.mjs', import.meta.url).pathname, APP = '/v1/apps/6819118647', COMMIT = 'a'.repeat(40);
const NEWS = 'Fees and codes\n• Alberta: 12 codes are new.', OLD_NOTES = 'Version 1.3.5 updates fee amounts. No account or sign-in is needed.\n\nAds: one banner at the bottom.\n\nLinks: Settings.';
const PERSON = { contactFirstName: 'Firstname', contactLastName: 'Lastname', contactPhone: '+1 555 0100', contactEmail: 'review@example.com' };

function apple(change = {}) {
  const w = {   // Apple's side, as it stands after 1.3.5 went on sale
    versions: [{ id: 'v135', attributes: { versionString: '1.3.5', appVersionState: 'READY_FOR_DISTRIBUTION', releaseType: 'AFTER_APPROVAL', copyright: '2026 Company' } }, { id: 'v134', attributes: { versionString: '1.3.4', appVersionState: 'REPLACED_WITH_NEW_VERSION', releaseType: 'AFTER_APPROVAL' } }],
    texts: {}, reviews: { v135: { id: 'r135', attributes: { ...PERSON, demoAccountRequired: false, notes: OLD_NOTES } } }, attached: {}, submissions: [], items: {}, writes: [], keepsReview: true, looks: 0,
    run: { id: 'run9', attributes: { number: 9, executionProgress: 'COMPLETE', completionStatus: 'SUCCEEDED', sourceCommit: { commitSha: COMMIT } } },
    build: { id: 'b9', attributes: { version: '9', processingState: 'VALID', usesNonExemptEncryption: false, expired: false, uploadedDate: '2027-01-15T06:00:00-08:00' } }, buildVersion: '1.3.7', ...change };
  const page = v => { w.texts[v.id] = [{ id: 'l' + v.id, attributes: { locale: 'en-CA', description: 'About', supportUrl: 'https://example.com', whatsNew: null } }]; if (w.keepsReview) w.reviews[v.id] = { id: 'r' + v.id, attributes: { ...w.reviews.v135.attributes } }; return v; };
  for (const v of w.versions) if (!w.texts[v.id]) page(v);
  w.server = http.createServer((q, r) => { let b = ''; q.on('data', d => b += d).on('end', () => {
    const out = (c, o) => { r.writeHead(c, { 'content-type': 'application/json' }); r.end(o === undefined ? '' : JSON.stringify(o)); }, ok = d => out(200, { data: d }), bad = (c, code, meta) => out(c, { errors: [{ code, title: 'stand-in', detail: 'stand-in ' + code, meta }] });
    const u = new URL(q.url, 'http://x'), P = u.pathname, d = b ? JSON.parse(b).data : null, A = d?.attributes;
    let good = false; try { const [h, p, s] = q.headers.authorization.replace('Bearer ', '').split('.'), H = JSON.parse(Buffer.from(h, 'base64url')), C = JSON.parse(Buffer.from(p, 'base64url')); good = crypto.verify('sha256', Buffer.from(h + '.' + p), { key: publicKey, dsaEncoding: 'ieee-p1363' }, Buffer.from(s, 'base64url')) && H.alg === 'ES256' && H.kid === 'TESTKEY123' && C.aud === 'appstoreconnect-v1' && C.iss === 'test-issuer' && C.exp - C.iat <= 1200; } catch {}
    if (!good) return bad(401, 'NOT_AUTHORIZED');
    let m; if (q.method !== 'GET') w.writes.push(q.method + ' ' + P);
    if (q.method === 'GET') {
      if (w.hiccup-- > 0) return bad(503, 'UNAVAILABLE');
      if (P === APP + '/appStoreVersions') return ok(w.versions);
      if (P === '/v1/reviewSubmissions') return ok(w.submissions.filter(s => u.searchParams.get('filter[state]').split(',').includes(s.attributes.state)));
      if ((m = P.match(/^\/v1\/reviewSubmissions\/(\w+)\/items$/))) return ok(w.items[m[1]] || []);
      if (P === '/v1/builds') return ok([w.build]);
      if (P === `/v1/builds/${w.build.id}/preReleaseVersion`) return ok({ id: 'p', attributes: { version: w.buildVersion } });
      if (P === APP + '/ciProduct') return ok({ id: 'product' });
      if (P === '/v1/ciProducts/product/buildRuns') { if (w.slow) Object.assign(w.run.attributes, w.looks++ < 2 ? { executionProgress: 'RUNNING', completionStatus: null } : { executionProgress: 'COMPLETE', completionStatus: 'SUCCEEDED' }); return ok([{ id: 'other', attributes: { number: 10, executionProgress: 'COMPLETE', completionStatus: 'SUCCEEDED', sourceCommit: { commitSha: 'b'.repeat(40) } } }, w.run]); }
      if (P === `/v1/ciBuildRuns/${w.run.id}/builds`) { if (w.slow) w.build.attributes.processingState = w.looks++ < 5 ? 'PROCESSING' : 'VALID'; return ok([w.build]); }
      if ((m = P.match(/^\/v1\/appStoreVersions\/(\w+)\/(\w+)$/))) {
        if (m[2] === 'appStoreVersionLocalizations') return ok(w.texts[m[1]]);
        if (m[2] === 'appStoreReviewDetail') return w.reviews[m[1]] ? ok(w.reviews[m[1]]) : bad(404, 'NOT_FOUND');
        if (m[2] === 'build') return ok(w.attached[m[1]] === w.build.id ? w.build : null);
      }
    }
    if (q.method === 'POST' && P === '/v1/appStoreVersions') { const v = { id: 'vnew', attributes: { appVersionState: 'PREPARE_FOR_SUBMISSION', ...(w.keepsReview && { copyright: '2026 Company' }), ...A } }; w.versions.unshift(v); page(v); return ok(v); }
    if (q.method === 'PATCH' && (m = P.match(/^\/v1\/appStoreVersions\/(\w+)$/)) && d.id === m[1]) { const v = w.versions.find(v => v.id === m[1]); Object.assign(v.attributes, A); return ok(v); }
    if (q.method === 'PATCH' && (m = P.match(/^\/v1\/appStoreVersionLocalizations\/l(\w+)$/)) && d.id === 'l' + m[1]) { Object.assign(w.texts[m[1]][0].attributes, A); return ok(w.texts[m[1]][0]); }
    if (q.method === 'POST' && P === '/v1/appStoreReviewDetails') { const id = d.relationships.appStoreVersion.data.id; return ok(w.reviews[id] = { id: 'r' + id, attributes: A }); }
    if (q.method === 'PATCH' && (m = P.match(/^\/v1\/appStoreReviewDetails\/r(\w+)$/)) && d.id === 'r' + m[1]) { Object.assign(w.reviews[m[1]].attributes, A); return ok(w.reviews[m[1]]); }
    if (q.method === 'PATCH' && (m = P.match(/^\/v1\/appStoreVersions\/(\w+)\/relationships\/build$/))) { w.attached[m[1]] = d.id; return out(204); }
    if (q.method === 'POST' && P === '/v1/reviewSubmissions') { const s = { id: 's1', attributes: { state: 'READY_FOR_REVIEW' } }; w.submissions.push(s); return ok(s); }
    if (q.method === 'POST' && P === '/v1/reviewSubmissionItems') { if (w.refuses) return bad(409, 'STATE_ERROR', { associatedErrors: { '/v1/appStoreVersions/x': [{ detail: 'a declaration is missing' }] } }); const s = d.relationships.reviewSubmission.data.id; (w.items[s] ||= []).push({ id: 'i', of: d.relationships.appStoreVersion.data.id }); return ok(w.items[s].at(-1)); }
    if (q.method === 'PATCH' && (m = P.match(/^\/v1\/reviewSubmissions\/(\w+)$/)) && A.submitted === true) { const v = w.versions.find(v => v.id === w.items[m[1]][0].of); if (!w.attached[v.id]) return bad(409, 'NO_BUILD'); v.attributes.appVersionState = w.submissions.find(s => s.id === m[1]).attributes.state = 'WAITING_FOR_REVIEW'; return ok({ id: m[1] }); }
    bad(404, 'NOT_FOUND ' + q.method + ' ' + P);
  }); });
  return w;
}
async function run(w, mode, env = {}) {
  if (!w.server.listening) await new Promise(r => w.server.listen(0, '127.0.0.1', r));
  w.writes = [];
  const p = spawn(process.execPath, [SCRIPT, mode], { env: { PATH: process.env.PATH, ASC_BASE: `http://127.0.0.1:${w.server.address().port}`, WAIT_MS: '1', ASC_KEY_ID: 'TESTKEY123', ASC_ISSUER_ID: 'test-issuer', ASC_KEY: KEY, COMMIT, VERSION: '1.3.7', NEWS, ...env } });
  let log = ''; p.stdout.on('data', d => log += d); p.stderr.on('data', d => log += d);
  const code = await new Promise(r => p.on('close', r));
  for (const secret of ['BEGIN PRIVATE', KEY.split('\n')[1], 'TESTKEY123', 'test-issuer', 'eyJ', ...Object.values(PERSON), 'one banner']) assert.ok(!log.includes(secret), `the log shows "${secret}"`);
  return { code, log, writes: w.writes };
}
const draft = (state, versionString = '1.3.7') => ({ versions: [{ id: 'vx', attributes: { versionString, appVersionState: state, releaseType: 'AFTER_APPROVAL' } }, { id: 'v135', attributes: { versionString: '1.3.5', appVersionState: 'READY_FOR_DISTRIBUTION', releaseType: 'AFTER_APPROVAL' } }] });
async function refused(why, change, mode = 'submit', env) { const w = apple(change), r = await run(w, mode, env); w.server.close(); assert.equal(r.code, 2, r.log); assert.match(r.log, why); assert.deepEqual(r.writes, [], 'something was changed'); }

test('look changes nothing', async () => {
  const w = apple(), r = await run(w, 'look'); w.server.close();
  assert.equal(r.code, 0, r.log); assert.deepEqual(r.writes, []); assert.match(r.log, /RESULT: on sale is 1\.3\.5; the way is free/); assert.match(r.log, /build 9 of 1\.3\.7: VALID/);
});
test('draft fills in the version page and sends nothing; submit then sends that one version', async () => {
  const w = apple(), r = await run(w, 'draft');
  assert.equal(r.code, 0, r.log); assert.match(r.log, /ready as a draft, nothing was sent/);
  assert.deepEqual(r.writes, ['POST /v1/appStoreVersions', 'PATCH /v1/appStoreVersionLocalizations/lvnew', 'PATCH /v1/appStoreReviewDetails/rvnew', 'PATCH /v1/appStoreVersions/vnew/relationships/build']);
  assert.equal(w.versions[0].attributes.releaseType, 'AFTER_APPROVAL'); assert.equal(w.versions[0].attributes.platform, 'IOS'); assert.equal(w.texts.vnew[0].attributes.whatsNew, NEWS); assert.equal(w.attached.vnew, 'b9');
  assert.equal(w.reviews.vnew.attributes.notes, "Version 1.3.7 updates the fee lists from the health authorities' published documents. No account or sign-in is needed.\n\nAds: one banner at the bottom.\n\nLinks: Settings.");
  const again = await run(w, 'submit'); w.server.close();
  assert.equal(again.code, 0, again.log); assert.match(again.log, /is with App Review \(WAITING_FOR_REVIEW\)/);
  assert.deepEqual(again.writes, ['PATCH /v1/appStoreVersions/vnew/relationships/build', 'POST /v1/reviewSubmissions', 'POST /v1/reviewSubmissionItems', 'PATCH /v1/reviewSubmissions/s1']);
  assert.deepEqual(w.items.s1.map(i => i.of), ['vnew']);
});
test('submit in one go, own words for App Review, a build that is not ready at first, Apple silent for a moment', async () => {
  const w = apple({ slow: true, hiccup: 2 }), r = await run(w, 'submit', { NOTES: 'Version 1.3.7 adds 12 codes.' }); w.server.close();
  assert.equal(r.code, 0, r.log); assert.match(r.log, /PROCESSING/); assert.ok(w.reviews.vnew.attributes.notes.startsWith('Version 1.3.7 adds 12 codes.\n\nAds:'));
});
test('the review contact and the copyright line are copied when Apple did not take them over', async () => {
  const w = apple({ keepsReview: false }), r = await run(w, 'draft'); w.server.close();
  assert.equal(r.code, 0, r.log); assert.equal(w.reviews.vnew.attributes.contactEmail, PERSON.contactEmail); assert.equal(w.versions[0].attributes.copyright, '2026 Company'); assert.match(w.reviews.vnew.attributes.notes, /^Version 1\.3\.7 .*\n\nAds/);
});
test('an empty submission left from before is used again', async () => {
  const w = apple({ submissions: [{ id: 's0', attributes: { state: 'READY_FOR_REVIEW' } }] }), r = await run(w, 'submit'); w.server.close();
  assert.equal(r.code, 0, r.log); assert.ok(!r.writes.includes('POST /v1/reviewSubmissions')); assert.equal(w.items.s0.length, 1);
});
test('Apple refuses the version: nothing is submitted and the reason is shown', async () => {
  const w = apple({ refuses: true }), r = await run(w, 'submit'); w.server.close();
  assert.equal(r.code, 2); assert.match(r.log, /a declaration is missing/); assert.ok(!r.writes.some(x => x === 'PATCH /v1/reviewSubmissions/s1'));
});
test('stops before it changes anything', async t => {
  const busy = s => ({ submissions: [{ id: 's0', attributes: { state: s } }], items: { s0: [{ id: 'i0' }] } });
  for (const [name, ...a] of [
    ['a submission is waiting', /with Apple/, busy('WAITING_FOR_REVIEW')], ['a submission was refused', /with Apple/, busy('UNRESOLVED_ISSUES')], ['something else lies in the submission', /with Apple/, busy('READY_FOR_REVIEW')],
    ['the version was refused', /not a draft but REJECTED/, draft('REJECTED')], ['the version is waiting for its release', /1\.3\.6 is under way/, draft('PENDING_DEVELOPER_RELEASE', '1.3.6')], ['another draft', /1\.3\.6 is under way/, draft('PREPARE_FOR_SUBMISSION', '1.3.6')],
    ['an older number', /1\.3\.5 is on sale already/, {}, 'submit', { VERSION: '1.3.4' }], ['the number on sale', /1\.3\.5 is on sale already/, {}, 'submit', { VERSION: '1.3.5' }], ['the build has another number', /the build is version 1\.3\.8/, { buildVersion: '1.3.8' }],
    ['the build failed', /build 9: FAILED/, { run: { id: 'run9', attributes: { number: 9, executionProgress: 'COMPLETE', completionStatus: 'FAILED', sourceCommit: { commitSha: COMMIT } } } }], ['no build of this commit', /no build of this commit[\s\S]*waited long enough/, {}, 'draft', { COMMIT: 'c'.repeat(40) }],
    ['Apple did not accept the build', /did not accept/, { build: { id: 'b9', attributes: { version: '9', processingState: 'INVALID' } } }], ['a build from elsewhere', /does not belong to run 9/, { build: { id: 'b9', attributes: { version: '202612251858', processingState: 'VALID' } } }],
    ['encryption not answered', /encryption/, { build: { id: 'b9', attributes: { version: '9', processingState: 'VALID', usesNonExemptEncryption: null } } }], ['the text names the other store', /2\.3\.10/, {}, 'draft', { NEWS: 'Also new on Google Play.' }],
    ['the text is too long', /up to 4000/, {}, 'draft', { NEWS: 'x'.repeat(4001) }], ['no text', /0 characters/, {}, 'draft', { NEWS: '' }], ['no key', /not stored here yet/, {}, 'draft', { ASC_KEY: '' }], ['no commit', /no commit/, {}, 'draft', { COMMIT: 'main' }],
  ]) await t.test(name, () => refused(...a));
});
