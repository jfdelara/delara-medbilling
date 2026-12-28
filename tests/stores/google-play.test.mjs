// scripts/stores/google-play.mjs and sign-android.sh against a stand-in for Google that runs inside this test: no network, no real key. Run: node --test tests/stores/*.mjs
import { test } from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http'; import crypto from 'node:crypto'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawn, spawnSync } from 'node:child_process';

const SCRIPT = new URL('../../scripts/stores/google-play.mjs', import.meta.url).pathname, SIGN = new URL('../../scripts/stores/sign-android.sh', import.meta.url).pathname;
const DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'play-')), FILE = path.join(DIR, 'app.aab'); fs.writeFileSync(FILE, 'the bundle'); process.on('exit', () => fs.rmSync(DIR, { recursive: true, force: true }));
const P = '/androidpublisher/v3/applications/ca.jfdelara.feedesk/', PROVIDER = 'projects/1/locations/global/workloadIdentityPools/github/providers/web', ACCOUNT = 'robot@example.iam.gserviceaccount.com', NEWS = '• Alberta: 12 codes are new.';
const release = (releaseName, state, versionCode, track = 'production') => ({ releaseName, track, releaseLifecycleState: 'RELEASE_LIFECYCLE_STATE_' + state, activeArtifacts: [{ versionCode }] });

function google(change = {}) {
  const w = { releases: [release('1.3.6', 'PUBLISHED', 1030601)], code: 1030701, listings: [{ language: 'en-CA', title: 'Fee Desk' }], edits: {}, sent: [], writes: [], hiccup: 0, ...change };
  w.server = http.createServer((q, r) => { const parts = []; q.on('data', d => parts.push(d)).on('end', () => {
    const body = Buffer.concat(parts), out = (c, o) => { r.writeHead(c, { 'content-type': 'application/json' }); r.end(o === undefined ? '' : JSON.stringify(o)); }, bad = (code, status, message) => out(code, { error: { code, status, message } });
    const u = new URL(q.url, 'http://x'), A = q.headers.authorization, J = () => JSON.parse(body); let m;
    if (u.pathname === '/oidc') return A === 'Bearer request-token' && u.searchParams.get('audience') === 'https://iam.googleapis.com/' + PROVIDER ? out(200, { value: 'github-says' }) : out(401, {});
    if (u.pathname === '/v1/token') return J().subjectToken === 'github-says' && J().audience === '//iam.googleapis.com/' + PROVIDER && !w.stranger ? out(200, { access_token: 'federated' }) : out(400, { error: 'invalid_grant', error_description: 'The given credential is rejected by the attribute condition.' });
    if (u.pathname === `/v1/projects/-/serviceAccounts/${ACCOUNT}:generateAccessToken`) return A === 'Bearer federated' && String(J().scope) === 'https://www.googleapis.com/auth/androidpublisher' ? out(200, { accessToken: 'lent-token' }) : bad(403, 'PERMISSION_DENIED', 'no');
    if (A !== 'Bearer lent-token') return bad(401, 'UNAUTHENTICATED', 'no');
    if (q.method === 'GET' && w.hiccup-- > 0) return bad(503, 'UNAVAILABLE', 'later');
    if (q.method === 'GET' && (m = u.pathname.match(/tracks\/(\w+)\/releases$/)) && u.pathname.startsWith(P + 'tracks/')) return out(200, m[1] === 'beta' ? {} : { releases: w.releases.filter(x => x.track === m[1]) });
    if (q.method !== 'GET') w.writes.push(q.method + ' ' + u.pathname.replace('/upload', '').replace(P, '') + u.search);
    if (w.denied) return bad(403, 'PERMISSION_DENIED', 'The caller does not have permission');
    if (q.method === 'POST' && u.pathname === P + 'edits') { w.edits.e1 = {}; return out(200, { id: 'e1' }); }
    const e = w.edits.e1; if (!e) return bad(404, 'NOT_FOUND', 'no such edit');
    if (q.method === 'POST' && u.pathname === '/upload' + P + 'edits/e1/bundles') return out(200, { versionCode: w.code, sha256: w.torn ? 'x' : crypto.createHash('sha256').update(body).digest('hex') });
    if (q.method === 'GET' && u.pathname === P + 'edits/e1/listings') return out(200, { listings: w.listings });
    if (u.pathname === P + 'edits/e1/tracks/production') { if (q.method === 'PUT') e.track = J(); return out(200, e.track); }
    if (q.method === 'POST' && u.pathname === P + 'edits/e1:validate') return w.invalid ? bad(400, 'INVALID_ARGUMENT', 'a declaration is missing') : out(200, { id: 'e1' });
    if (q.method === 'POST' && u.pathname === P + 'edits/e1:commit') { if (w.releases.some(x => x.releaseLifecycleState.endsWith('IN_REVIEW'))) return u.searchParams.get('changesInReviewBehavior') === 'ERROR_IF_IN_REVIEW' ? bad(400, 'FAILED_PRECONDITION', 'changes are in review') : out(200, {}); w.sent.push(e.track); w.releases.push(release(e.track.releases[0].name, w.after || 'IN_REVIEW', Number(e.track.releases[0].versionCodes[0]))); delete w.edits.e1; return out(200, { id: 'e1' }); }
    if (q.method === 'DELETE' && u.pathname === P + 'edits/e1') { delete w.edits.e1; return out(204); }
    bad(404, 'NOT_FOUND', q.method + ' ' + u.pathname);
  }); });
  return w;
}
async function run(w, mode, env = {}, file = FILE) {
  await new Promise(r => w.server.listen(0, '127.0.0.1', r)); const base = `http://127.0.0.1:${w.server.address().port}`;
  const p = spawn(process.execPath, [SCRIPT, mode, file], { env: { PATH: process.env.PATH, GOOGLE_BASE: base, WAIT_MS: '1', ACTIONS_ID_TOKEN_REQUEST_URL: base + '/oidc?v=1', ACTIONS_ID_TOKEN_REQUEST_TOKEN: 'request-token', GOOGLE_PROVIDER: PROVIDER, GOOGLE_ACCOUNT: ACCOUNT, VERSION: '1.3.7', NEWS, ...env } });
  let log = ''; p.stdout.on('data', d => log += d); p.stderr.on('data', d => log += d); const code = await new Promise(r => p.on('close', r)); w.server.close();
  for (const secret of ['lent-token', 'federated', 'github-says', 'request-token']) assert.ok(!log.includes(secret), `the log shows "${secret}"`);
  assert.deepEqual(w.edits, {}, 'a draft was left open at Google');
  return { code, log };
}
async function refused(why, change, mode = 'send', env, file) { const w = google(change), r = await run(w, mode, env, file); assert.equal(r.code, 2, r.log); assert.match(r.log, why); assert.deepEqual(w.sent, []); return w; }

test('look changes nothing', async () => {
  const w = google({ hiccup: 2, releases: [release('1.3.5', 'PUBLISHED', 1030501), release('1.3.6', 'IN_REVIEW', 1030601), release('1.3.6', 'PUBLISHED', 1030601, 'internal')] }), r = await run(w, 'look');
  assert.equal(r.code, 0, r.log); assert.deepEqual(w.writes, []); assert.match(r.log, /RESULT: on Google Play is 1\.3\.5; 1\.3\.6 is IN_REVIEW/); assert.match(r.log, /internal: 1\.3\.6/);
});
test('try lets Google check the file and throws the draft away, also while a version is in review', async () => {
  const w = google({ releases: [release('1.3.5', 'PUBLISHED', 1030501), release('1.3.6', 'IN_REVIEW', 1030601)] }), r = await run(w, 'try');
  assert.equal(r.code, 0, r.log); assert.match(r.log, /RESULT: the trial went well/); assert.deepEqual(w.sent, []);
  assert.deepEqual(w.writes, ['POST edits', 'POST edits/e1/bundles?uploadType=media', 'PUT edits/e1/tracks/production', 'POST edits/e1:validate', 'DELETE edits/e1']);
});
test('send puts the version into the production track for everybody', async () => {
  const w = google(), r = await run(w, 'send');
  assert.equal(r.code, 0, r.log); assert.match(r.log, /RESULT: version 1\.3\.7, number 1030701, is with Google \(IN_REVIEW\)/);
  assert.deepEqual(w.sent, [{ track: 'production', releases: [{ name: '1.3.7', versionCodes: ['1030701'], status: 'completed', releaseNotes: [{ language: 'en-CA', text: NEWS }] }] }]);
  assert.equal(w.writes.at(-1), 'POST edits/e1:commit?changesInReviewBehavior=ERROR_IF_IN_REVIEW');
});
test('says so when Google wants a click in Play Console', () => { const w = google({ after: 'NOT_SENT_FOR_REVIEW' }); return run(w, 'send').then(r => { assert.equal(r.code, 2); assert.match(r.log, /NOT_SENT_FOR_REVIEW.*Publishing overview/); }); });
test('sends nothing', async t => {
  for (const [name, ...a] of [
    ['a version is in review', /1\.3\.6 is IN_REVIEW/, { releases: [release('1.3.5', 'PUBLISHED', 1030501), release('1.3.6', 'IN_REVIEW', 1030601)] }], ['something is in review on another track', /1\.3\.6 is IN_REVIEW/, { releases: [release('1.3.5', 'PUBLISHED', 1030501), release('1.3.6', 'IN_REVIEW', 1030601, 'alpha')] }],
    ['a version was refused', /1\.3\.6 is NOT_APPROVED/, { releases: [release('1.3.5', 'PUBLISHED', 1030501), release('1.3.6', 'NOT_APPROVED', 1030601)] }], ['a version waits for a click', /APPROVED_NOT_PUBLISHED/, { releases: [release('1.3.6', 'APPROVED_NOT_PUBLISHED', 1030601)] }],
    ['the number belongs to another version', /1030801 does not belong to version 1\.3\.7/, { code: 1030801 }], ['the number was used', /1030701 is not higher than 1030701/, { releases: [release('1.3.7', 'PUBLISHED', 1030701)] }], ['the file arrived damaged', /another file/, { torn: true }],
    ['Google finds a fault', /INVALID_ARGUMENT \| a declaration is missing/, { invalid: true }], ['the robot account may not', /PERMISSION_DENIED/, { denied: true }], ['a store page in French', /fr-CA needs a text/, { listings: [{ language: 'en-CA' }, { language: 'fr-CA' }] }],
    ['the text is too long', /up to 500/, {}, 'try', { NEWS: 'x'.repeat(501) }], ['the text names Apple', /names Apple/, {}, 'try', { NEWS: 'Fits every iPhone size.' }], ['no file', /no file/, {}, 'try', {}, '/nowhere.aab'], ['no version', /no version/, {}, 'try', { VERSION: '' }],
    ['not set up', /not set up yet/, {}, 'look', { GOOGLE_PROVIDER: '' }], ['another workflow', /rejected by the attribute condition/, { stranger: true }, 'look'],
  ]) await t.test(name, () => refused(...a));
});

const sh = (cmd, args, env = {}) => spawnSync(cmd, args, { encoding: 'utf8', env: { PATH: process.env.PATH, HOME: DIR, ...env } });
test('signing: only with the key that Google knows, and without a trace of the password', { skip: sh('jarsigner', ['-help']).error ? 'no Java here' : false }, () => {
  const PW = 'a-long-test-password', p12 = path.join(DIR, 'k.p12'), app = path.join(DIR, 'in.aab'), out = path.join(DIR, 'out.aab');
  assert.equal(sh('keytool', ['-genkeypair', '-alias', 'upload', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '9999', '-dname', 'CN=Test', '-storetype', 'PKCS12', '-keystore', p12, '-storepass', PW]).status, 0);
  fs.mkdirSync(path.join(DIR, 'base')); fs.writeFileSync(path.join(DIR, 'base', 'a.txt'), 'a'); assert.equal(sh('jar', ['cfM', app, '-C', DIR, 'base']).status, 0);
  const sha1 = sh('keytool', ['-list', '-v', '-keystore', p12, '-storepass', PW]).stdout.match(/SHA1: ([0-9A-F:]+)/)[1], key = { ANDROID_UPLOAD_KEY: fs.readFileSync(p12).toString('base64'), ANDROID_UPLOAD_PASSWORD: PW };
  const go = (env, from = app) => { const r = sh('bash', [SIGN, from, out], env); assert.ok(!(r.stdout + r.stderr).includes(PW), 'the password is in the log'); return r; };
  const other = go(key); assert.equal(other.status, 2); assert.match(other.stdout, /a key that Google does not know/); assert.ok(!fs.existsSync(out));
  const wrong = go({ ...key, ANDROID_UPLOAD_PASSWORD: 'something-else' }); assert.equal(wrong.status, 2); assert.match(wrong.stdout, /signing did not work/);
  const none = go({}); assert.equal(none.status, 2); assert.match(none.stdout, /not stored here yet/);
  const good = go({ ...key, KNOWN_SHA1: sha1 }); assert.equal(good.status, 0, good.stdout + good.stderr); assert.match(sh('jarsigner', ['-verify', out]).stdout, /jar verified/);
  const twice = go({ ...key, KNOWN_SHA1: sha1 }, out); assert.equal(twice.status, 2); assert.match(twice.stdout, /signed already/);
});
