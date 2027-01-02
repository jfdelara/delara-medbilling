// Brings a finished iPhone build of Fee Desk into App Store Connect's version page and, when asked, to App Review.
// Runs on GitHub (workflow "Phone apps to the stores"); the build itself comes from Xcode Cloud, started by the branch iphone-release of feedesk-ios.
//
//   node app-store.mjs look     reads only: the versions, the newest builds, what is with Apple
//   node app-store.mjs draft    finds the build made from COMMIT, makes version VERSION if it isn't there, writes "What's New" and the first
//                               paragraph of the review notes, attaches the build, and stops
//   node app-store.mjs submit   the same, then sends this version, and nothing else, to App Review. It goes on sale by itself once approved
//
// ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY: the App Store Connect key. COMMIT, VERSION, NEWS, NOTES: what to send.
// GitHub shows this log to everybody: never print the key, a token, a name, an address or the review notes.
import crypto from 'node:crypto';

const APP = '6819118647', BASE = process.env.ASC_BASE || 'https://api.appstoreconnect.apple.com', WAIT = Number(process.env.WAIT_MS || 30000);
const mode = process.argv[2], { ASC_KEY_ID: KID, ASC_ISSUER_ID: ISS, ASC_KEY: KEY, COMMIT = '', VERSION = '' } = process.env;
const NEWS = (process.env.NEWS || '').replace(/\r/g, '').trim(), NOTES = (process.env.NOTES || '').replace(/\r/g, '').trim();
const stop = why => { console.log('STOP: ' + why); process.exit(2); };
if (!['look', 'draft', 'submit'].includes(mode)) stop('look, draft or submit');
if (!KID || !ISS || !KEY) stop('the App Store Connect key is not stored here yet');

const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64url');
const token = () => {
  const t = Math.floor(Date.now() / 1000), h = b64({ alg: 'ES256', kid: KID, typ: 'JWT' }) + '.' + b64({ iss: ISS, iat: t, exp: t + 600, aud: 'appstoreconnect-v1' });
  return h + '.' + crypto.sign('sha256', Buffer.from(h), { key: KEY, dsaEncoding: 'ieee-p1363' }).toString('base64url');
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function api(method, path, data) {
  for (let i = 0; ; i++) {
    const r = await fetch(BASE + path, { method, headers: { Authorization: 'Bearer ' + token(), ...(data ? { 'Content-Type': 'application/json' } : {}) }, body: data && JSON.stringify({ data }) }).catch(e => ({ status: 0, why: e.message }));
    if (method === 'GET' && i < 4 && (r.status === 0 || r.status === 429 || r.status >= 500)) { await sleep(WAIT); continue; }   // only reading is repeated
    if (r.status === 0) stop(`${method} ${path.split('?')[0]}: no answer (${r.why})`);
    const j = await r.json().catch(() => ({}));
    if (r.ok) return j.data;
    if (r.status === 404 && method === 'GET') return null;
    stop(`${method} ${path.split('?')[0]} HTTP ${r.status}: ` + (j.errors || []).map(e => [e.code, e.title, e.detail, ...Object.values(e.meta?.associatedErrors || {}).flat().map(a => a.detail)].filter(Boolean).join(' | ')).join('; '));
  }
}
const stateOf = v => v.attributes.appVersionState || v.attributes.appStoreState;
const versions = () => api('GET', `/v1/apps/${APP}/appStoreVersions?filter[platform]=IOS&limit=20`);
const newer = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); return false; };

// What is with Apple now. ON_SALE: the version people have. DONE: older ones. Everything else is under way
const ON_SALE = ['READY_FOR_DISTRIBUTION', 'READY_FOR_SALE'], DONE = ['REPLACED_WITH_NEW_VERSION', 'REMOVED_FROM_SALE', 'DEVELOPER_REMOVED_FROM_SALE'], DRAFT = 'PREPARE_FOR_SUBMISSION';
const all = await versions() || stop('no versions');
const live = all.find(v => ON_SALE.includes(stateOf(v)));
for (const v of all.filter(v => !DONE.includes(stateOf(v)))) console.log(`version ${v.attributes.versionString}: ${stateOf(v)}, release ${v.attributes.releaseType}`);
const open = await api('GET', `/v1/reviewSubmissions?filter[app]=${APP}&filter[platform]=IOS&filter[state]=READY_FOR_REVIEW,WAITING_FOR_REVIEW,IN_REVIEW,UNRESOLVED_ISSUES,CANCELING,COMPLETING`) || [];
const waiting = [];
for (const s of open) { const n = (await api('GET', `/v1/reviewSubmissions/${s.id}/items`) || []).length; console.log(`submission: ${s.attributes.state}, ${n} item(s)`); if (s.attributes.state !== 'READY_FOR_REVIEW' || n) waiting.push(s); }

if (mode === 'look') {
  for (const b of await api('GET', `/v1/builds?filter[app]=${APP}&sort=-uploadedDate&limit=5`) || []) {
    const p = await api('GET', `/v1/builds/${b.id}/preReleaseVersion`);
    console.log(`build ${b.attributes.version} of ${p?.attributes.version}: ${b.attributes.processingState}, uploaded ${b.attributes.uploadedDate}${b.attributes.expired ? ', expired' : ''}`);
  }
  console.log(`RESULT: on sale is ${live?.attributes.versionString || 'nothing'}; ${waiting.length ? 'a submission is with Apple' : 'the way is free'}`);
  process.exit(0);
}

if (!/^\d+(\.\d+){1,2}$/.test(VERSION)) stop('no version');
if (!/^[0-9a-f]{40}$/.test(COMMIT)) stop('no commit');
if (NEWS.length < 10 || NEWS.length > 4000) stop(`"What's New" has ${NEWS.length} characters; Apple takes up to 4000`);
if (/android|google play/i.test(NEWS + NOTES)) stop('Apple refuses texts that name Android or Google Play (guideline 2.3.10)');
if (waiting.length) stop('a submission is with Apple. Wait for it, or bring its reason to the owner');
if (live && !newer(VERSION, live.attributes.versionString)) stop(`${live.attributes.versionString} is on sale already`);
let v = all.find(x => x.attributes.versionString === VERSION);
if (v && stateOf(v) !== DRAFT) stop(`version ${VERSION} is not a draft but ${stateOf(v)}`);   // also a refused one: its reason goes to the owner first
const other = all.find(x => x !== v && !ON_SALE.includes(stateOf(x)) && !DONE.includes(stateOf(x)));
if (other) stop(`version ${other.attributes.versionString} is under way (${stateOf(other)})`);

// The build that Xcode Cloud made from this very commit
let build;
for (let i = 0; ; i++) {
  const product = await api('GET', `/v1/apps/${APP}/ciProduct`) || stop('Xcode Cloud does not know the app');
  const runs = (await api('GET', `/v1/ciProducts/${product.id}/buildRuns?sort=-number&limit=50`) || []).filter(r => r.attributes.sourceCommit?.commitSha === COMMIT);
  const run = runs.find(r => r.attributes.completionStatus === 'SUCCEEDED') || runs[0];
  let say = 'Xcode Cloud has no build of this commit yet';
  if (run) {
    const a = run.attributes; say = `Xcode Cloud build ${a.number}: ${a.completionStatus || a.executionProgress}`;
    if (a.executionProgress === 'COMPLETE' && a.completionStatus !== 'SUCCEEDED') stop(say);
    if (a.completionStatus === 'SUCCEEDED') {
      const made = await api('GET', `/v1/ciBuildRuns/${run.id}/builds`) || [];
      if (made.length > 1) stop(`${made.length} builds came from one run`);
      build = made[0]; say += `, in App Store Connect: ${build?.attributes.processingState || 'not there yet'}`;
      if (build && build.attributes.version !== String(a.number)) stop(`build ${build.attributes.version} does not belong to run ${a.number}`);
    }
  }
  console.log(say);
  const s = build?.attributes.processingState;
  if (s === 'VALID') break;
  if (['INVALID', 'FAILED'].includes(s)) stop('Apple did not accept the build');
  if (i >= 60) stop('waited long enough');
  await sleep(WAIT);
}
const pre = await api('GET', `/v1/builds/${build.id}/preReleaseVersion`);
if (pre?.attributes.version !== VERSION) stop(`the build is version ${pre?.attributes.version}, not ${VERSION}`);
if (build.attributes.usesNonExemptEncryption !== false) stop('the encryption answer is not "no" for this build');
if (build.attributes.expired) stop('the build has expired');

if (!v) {
  v = await api('POST', '/v1/appStoreVersions', { type: 'appStoreVersions', attributes: { platform: 'IOS', versionString: VERSION, releaseType: 'AFTER_APPROVAL' }, relationships: { app: { data: { type: 'apps', id: APP } } } });
  console.log(`version ${VERSION} made`);
}
if (v.attributes.releaseType !== 'AFTER_APPROVAL') stop('automatic release is not set');
if (!v.attributes.copyright && live?.attributes.copyright) v = await api('PATCH', `/v1/appStoreVersions/${v.id}`, { type: 'appStoreVersions', id: v.id, attributes: { copyright: live.attributes.copyright } });

// Apple takes over all texts and pictures of the version before; only "What's New" starts empty
const texts = () => api('GET', `/v1/appStoreVersions/${v.id}/appStoreVersionLocalizations?limit=50`);
const before = await texts(); if (!before?.length) stop('the new version has no texts');
for (const l of before) {
  if (!/^en/.test(l.attributes.locale)) stop(`the store page ${l.attributes.locale} needs a text in its own language`);
  if (!l.attributes.description || !l.attributes.supportUrl) stop(`the store text ${l.attributes.locale} is not complete`);
  if ((l.attributes.whatsNew || '').trim() !== NEWS) await api('PATCH', `/v1/appStoreVersionLocalizations/${l.id}`, { type: 'appStoreVersionLocalizations', id: l.id, attributes: { whatsNew: NEWS } });
}
for (const l of await texts()) { if ((l.attributes.whatsNew || '').replace(/\r/g, '').trim() !== NEWS) stop(`"What's New" was not saved in ${l.attributes.locale}`); console.log(`"What's New" is saved in ${l.attributes.locale}, ${NEWS.length} characters`); }

// The review notes begin with one paragraph about the version ("Version 1.3.5 updates ..."); the rest stays
const review = x => api('GET', `/v1/appStoreVersions/${x.id}/appStoreReviewDetail`), CONTACT = ['contactFirstName', 'contactLastName', 'contactPhone', 'contactEmail'];
let detail = await review(v);
if (!detail && live) {   // Apple normally takes it over from the version before
  const a = (await review(live))?.attributes || {};
  detail = await api('POST', '/v1/appStoreReviewDetails', { type: 'appStoreReviewDetails', attributes: Object.fromEntries([...CONTACT, 'demoAccountRequired', 'notes'].map(k => [k, a[k]])), relationships: { appStoreVersion: { data: { type: 'appStoreVersions', id: v.id } } } });
  console.log('the contact for App Review is taken from the version on sale');
}
if (!detail || CONTACT.some(k => !detail.attributes[k])) stop('the contact for App Review is not complete');
const old = (detail.attributes.notes || '').replace(/\r/g, '').trim(), rest = old.replace(/^Version \d[^\n]*(\n|$)/, '').trim();
const notes = [NOTES || `Version ${VERSION} updates the fee lists from the health authorities' published documents. No account or sign-in is needed.`, rest].filter(Boolean).join('\n\n');
if (notes.length > 4000) stop('the review notes are longer than 4000 characters');
if (notes !== old) await api('PATCH', `/v1/appStoreReviewDetails/${detail.id}`, { type: 'appStoreReviewDetails', id: detail.id, attributes: { notes } });
if (((await review(v)).attributes.notes || '').replace(/\r/g, '').trim() !== notes) stop('the review notes were not saved');
console.log(`review notes saved, ${notes.length} characters, ${rest ? 'the older paragraphs kept' : 'one paragraph'}`);

await api('PATCH', `/v1/appStoreVersions/${v.id}/relationships/build`, { type: 'builds', id: build.id });
if ((await api('GET', `/v1/appStoreVersions/${v.id}/build`))?.id !== build.id) stop('the build is not attached');
console.log(`build ${build.attributes.version} attached`);
if (mode === 'draft') { console.log(`RESULT: version ${VERSION} is ready as a draft, nothing was sent to App Review`); process.exit(0); }

const sub = open[0] || await api('POST', '/v1/reviewSubmissions', { type: 'reviewSubmissions', attributes: { platform: 'IOS' }, relationships: { app: { data: { type: 'apps', id: APP } } } });
await api('POST', '/v1/reviewSubmissionItems', { type: 'reviewSubmissionItems', relationships: { reviewSubmission: { data: { type: 'reviewSubmissions', id: sub.id } }, appStoreVersion: { data: { type: 'appStoreVersions', id: v.id } } } });
const items = await api('GET', `/v1/reviewSubmissions/${sub.id}/items`); if (items?.length !== 1) stop(`${items?.length} items in the submission instead of 1`);
await api('PATCH', `/v1/reviewSubmissions/${sub.id}`, { type: 'reviewSubmissions', id: sub.id, attributes: { submitted: true } });
let end; for (let i = 0; i < 6; i++) { await sleep(Math.min(WAIT, 5000)); end = stateOf((await versions()).find(x => x.id === v.id)); if (end !== DRAFT) break; }
if (end === DRAFT) stop('Apple still shows a draft after the submission');
console.log(`RESULT: version ${VERSION}, build ${build.attributes.version}, is with App Review (${end}). It goes on sale by itself once approved`);
