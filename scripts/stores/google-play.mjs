// Sends a signed Android bundle of Fee Desk to Google Play. Runs on GitHub (workflow "Phone apps to the stores").
//
//   node google-play.mjs look              reads only: what people have and what is in review, on every track
//   node google-play.mjs try FILE.aab      uploads the file into a draft, lets Google check it, and throws the draft away: nothing is sent
//   node google-play.mjs send FILE.aab     the same, then sends it to Google's review for the production track. It goes live by itself once approved
//
// No Google key is stored anywhere. GitHub vouches for this workflow, Google Cloud believes that only for this repository's environment "stores"
// (GOOGLE_PROVIDER) and lends the robot account GOOGLE_ACCOUNT for half an hour. In Play Console that account may only release Fee Desk.
// VERSION, NEWS: what to send. GitHub shows this log to everybody: never print a token.
import crypto from 'node:crypto'; import fs from 'node:fs';

const PKG = 'ca.jfdelara.feedesk', TEST = process.env.GOOGLE_BASE, WAIT = Number(process.env.WAIT_MS || 10000);
const PLAY = TEST || 'https://androidpublisher.googleapis.com', STS = TEST || 'https://sts.googleapis.com', IAM = TEST || 'https://iamcredentials.googleapis.com';
const [mode, file] = process.argv.slice(2), { VERSION = '', GOOGLE_PROVIDER: PROVIDER, GOOGLE_ACCOUNT: ACCOUNT } = process.env, NEWS = (process.env.NEWS || '').replace(/\r/g, '').trim();
const sleep = ms => new Promise(r => setTimeout(r, ms));
let AUTH, draft;   // the address of Google's draft ("edit") as long as one is open
const drop = async () => { const d = draft; draft = null; if (d) await fetch(d, { method: 'DELETE', headers: AUTH }).catch(() => {}); };
const stop = async why => { await drop(); console.log('STOP: ' + why); process.exit(2); };
if (!['look', 'try', 'send'].includes(mode)) await stop('look, try or send');
if (!PROVIDER || !ACCOUNT) await stop('the Google side is not set up yet');

async function ask(who, method, url, headers, body) {
  for (let i = 0; ; i++) {
    const r = await fetch(url, { method, headers, body }).catch(e => ({ status: 0, why: e.message }));
    if (method === 'GET' && i < 4 && (r.status === 0 || r.status === 429 || r.status >= 500)) { await sleep(WAIT); continue; }   // only reading is repeated
    if (r.status === 0) await stop(`${who}: no answer (${r.why})`);
    const j = await r.json().catch(() => ({}));
    if (r.ok) return j;
    const e = j.error || {}; await stop(`${who} HTTP ${r.status}: ` + (typeof e === 'string' ? `${e} ${j.error_description || ''}` : [e.status, e.message].filter(Boolean).join(' | ')));
  }
}
const JSON_TYPE = { 'Content-Type': 'application/json' };
async function borrow() {
  const { ACTIONS_ID_TOKEN_REQUEST_URL: url, ACTIONS_ID_TOKEN_REQUEST_TOKEN: t } = process.env; if (!url || !t) await stop('GitHub gives this job no identity (permissions: id-token)');
  const github = await ask('GitHub', 'GET', `${url}&audience=${encodeURIComponent('https://iam.googleapis.com/' + PROVIDER)}`, { Authorization: 'Bearer ' + t });
  const google = await ask('Google (who are you)', 'POST', STS + '/v1/token', JSON_TYPE, JSON.stringify({ audience: '//iam.googleapis.com/' + PROVIDER, grantType: 'urn:ietf:params:oauth:grant-type:token-exchange', requestedTokenType: 'urn:ietf:params:oauth:token-type:access_token', scope: 'https://www.googleapis.com/auth/cloud-platform', subjectTokenType: 'urn:ietf:params:oauth:token-type:jwt', subjectToken: github.value }));
  return (await ask('Google (robot account)', 'POST', `${IAM}/v1/projects/-/serviceAccounts/${ACCOUNT}:generateAccessToken`, { ...JSON_TYPE, Authorization: 'Bearer ' + google.access_token }, JSON.stringify({ scope: ['https://www.googleapis.com/auth/androidpublisher'], lifetime: '1800s' }))).accessToken;
}
AUTH = { Authorization: 'Bearer ' + await borrow() };
const play = (method, path, data) => ask(`${method} ${path.split('?')[0]}`, method, `${PLAY}/androidpublisher/v3/applications/${PKG}/${path}`, data ? { ...AUTH, ...JSON_TYPE } : AUTH, data && JSON.stringify(data));

// What people have and what is in review
const TRACKS = ['production', 'beta', 'alpha', 'internal'], state = r => (r.releaseLifecycleState || 'UNKNOWN').replace('RELEASE_LIFECYCLE_STATE_', ''), codes = r => (r.activeArtifacts || []).map(a => Number(a.versionCode));
async function releases(quiet) {
  const all = [];
  for (const track of TRACKS) for (const r of (await play('GET', `tracks/${track}/releases`)).releases || []) { all.push({ track, name: r.releaseName, state: state(r), codes: codes(r) }); if (!quiet) console.log(`${track}: ${r.releaseName} (${codes(r)}) ${state(r)}`); }
  return all;
}
const now = await releases(), shop = now.filter(r => r.track === 'production'), online = shop.find(r => r.state === 'PUBLISHED');
const busy = now.find(r => r.state === 'IN_REVIEW') || shop.find(r => r.state !== 'PUBLISHED');
if (mode === 'look') { console.log(`RESULT: on Google Play is ${online ? online.name : 'nothing'}; ${busy ? `${busy.name} is ${busy.state}` : 'the way is free'}`); process.exit(0); }

// The file, the number and the text
if (!/^\d+\.\d+\.\d+$/.test(VERSION)) await stop('no version');
const [a, b, c] = VERSION.split('.').map(Number), first = ((a * 100 + b) * 100 + c) * 100;   // 1.3.7 is 1030700, its builds are 1030701 to 1030799
if (NEWS.length < 10 || NEWS.length > 500) await stop(`"What's new" has ${NEWS.length} characters; Google Play takes up to 500`);
if (/iphone|ipad|app store|apple/i.test(NEWS)) await stop('the text for Google Play names Apple or an iPhone');
if (!file || !fs.existsSync(file)) await stop('no file');
const highest = Math.max(0, ...now.flatMap(r => r.codes)), data = fs.readFileSync(file), sum = crypto.createHash('sha256').update(data).digest('hex');
if (mode === 'send' && busy) await stop(`${busy.name} is ${busy.state}. Google starts its review again when something is sent now: wait, or bring its reason to the owner`);

const edit = (await play('POST', 'edits', {})).id, E = `edits/${edit}`; if (!edit) await stop('Google opened no draft');
draft = `${PLAY}/androidpublisher/v3/applications/${PKG}/${E}`;
const up = await ask('upload', 'POST', `${PLAY}/upload/androidpublisher/v3/applications/${PKG}/${E}/bundles?uploadType=media`, { ...AUTH, 'Content-Type': 'application/octet-stream' }, data);
console.log(`uploaded: number ${up.versionCode}, ${(data.length / 1e6).toFixed(1)} MB`);
if (up.sha256 !== sum) await stop('Google received another file');
if (!(up.versionCode > first && up.versionCode < first + 100)) await stop(`the number ${up.versionCode} does not belong to version ${VERSION}`);
if (up.versionCode <= highest) await stop(`the number ${up.versionCode} is not higher than ${highest}, which Google has already`);

const pages = (await play('GET', `${E}/listings`)).listings || [], other = pages.find(p => !/^en/.test(p.language));
if (!pages.length || other) await stop(other ? `the store page ${other.language} needs a text in its own language` : 'no store page');
await play('PUT', `${E}/tracks/production`, { track: 'production', releases: [{ name: VERSION, versionCodes: [String(up.versionCode)], status: 'completed', releaseNotes: pages.map(p => ({ language: p.language, text: NEWS })) }] });
const saved = (await play('GET', `${E}/tracks/production`)).releases || [];
if (saved.length !== 1 || String(saved[0].versionCodes) !== String(up.versionCode) || saved[0].releaseNotes?.length !== pages.length || saved[0].releaseNotes.some(n => n.text.trim() !== NEWS)) await stop('Google did not save the release as it was sent');
await play('POST', `${E}:validate`);
console.log(`Google checked version ${VERSION}, number ${up.versionCode}, and found nothing wrong`);
if (mode === 'try') { await drop(); console.log("RESULT: the trial went well and its draft is thrown away. Nothing was sent to Google's review"); process.exit(0); }

await play('POST', `${E}:commit?changesInReviewBehavior=ERROR_IF_IN_REVIEW`); draft = null;
let end; for (let i = 0; i < 12; i++) { end = (await releases(true)).find(r => r.track === 'production' && r.codes.includes(up.versionCode)); if (end && end.state !== 'DRAFT') break; await sleep(WAIT); }
if (!['IN_REVIEW', 'PUBLISHED'].includes(end?.state)) await stop(`version ${VERSION} was sent, but Google shows it as ${end?.state || 'nothing yet'}. Look at "Publishing overview" in Play Console`);
console.log(`RESULT: version ${VERSION}, number ${up.versionCode}, is with Google (${end.state}). It goes live by itself once approved`);
