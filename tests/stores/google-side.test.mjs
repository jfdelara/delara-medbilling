// scripts/stores/google-side.sh against a stand-in for Google's program: no network, no account. Run: node --test tests/stores/*.mjs
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';

const SCRIPT = new URL('../../scripts/stores/google-side.sh', import.meta.url).pathname, STORES = new URL('../../.github/workflows/stores.yml', import.meta.url).pathname;
// Keeps what was made as files in $S. A new project is not known at once: the first two calls after it fail, as at Google
const GCLOUD = `#!/bin/bash
[ "$1" = --quiet ] || { echo "ERROR: would wait for an answer"; exit 1; }; shift
echo "$*" >> "$S/calls"; [ ! -t 0 ] && [ -n "$(cat)" ] && { echo "ERROR: read the script"; exit 1; }
last() { for a in "$@"; do case $a in "$O"=*) echo "\${a#*=}" ;; esac; done; }; opt() { O=$1; shift; last "$@"; }
no() { echo "ERROR: (gcloud) $*" >&2; exit 1; }
[ -e "$S/late" ] && case "$*" in "projects list"*) ;; *) n=$(cat "$S/late"); [ "$n" -gt 0 ] && { echo $((n - 1)) > "$S/late"; no "PERMISSION_DENIED: not known yet"; } ;; esac
case "$*" in
  "projects list"*) [ -e "$S/locked" ] && no "UNAUTHENTICATED"; cat "$S/project" 2>/dev/null; exit 0 ;;
  "projects create"*) [ -e "$S/terms" ] && no "Callers must accept Terms of Service"; [ "$3" = "$(cat "$S/taken" 2>/dev/null)" ] && no "ALREADY_EXISTS"; echo "$3" > "$S/project"; echo 2 > "$S/late" ;;
  "projects describe"*) [ "$3" = "$(cat "$S/project")" ] || no NOT_FOUND; [ -n "$(opt --format "$@")" ] && echo 123456789 ; exit 0 ;;
  "services enable"*) echo "\${*:3:5}" > "$S/services" ;;
  "iam service-accounts describe"*) [ -e "$S/robot" ] || no NOT_FOUND ;;
  "iam service-accounts create"*) echo "$4" > "$S/robot" ;;
  "iam workload-identity-pools describe"*) [ -e "$S/pool" ] || no NOT_FOUND ;;
  "iam workload-identity-pools create"*) echo "$4" > "$S/pool" ;;
  "iam workload-identity-pools providers describe"*) [ -e "$S/condition" ] || no NOT_FOUND; [ -n "$(opt --format "$@")" ] && cat "$S/condition"; exit 0 ;;
  "iam workload-identity-pools providers create-oidc"*|"iam workload-identity-pools providers update-oidc"*) opt --attribute-condition "$@" > "$S/condition"; opt --attribute-mapping "$@" > "$S/map"; opt --issuer-uri "$@" > "$S/issuer" ;;
  "iam service-accounts add-iam-policy-binding"*) m=$(opt --member "$@"); grep -qxF "$m" "$S/may" 2>/dev/null || echo "$m" >> "$S/may" ;;
  "iam service-accounts get-iam-policy"*) cat "$S/may" ;;
  "iam service-accounts keys list"*) cat "$S/keys" 2>/dev/null; exit 0 ;;
  *) no "Invalid choice: $*" ;;
esac
`;
function google(files = {}) {
  const S = fs.mkdtempSync(path.join(os.tmpdir(), 'side-')); process.on('exit', () => fs.rmSync(S, { recursive: true, force: true }));
  fs.writeFileSync(path.join(S, 'gcloud'), GCLOUD, { mode: 0o755 }); for (const [n, t] of Object.entries(files)) fs.writeFileSync(path.join(S, n), t);
  const read = n => fs.existsSync(path.join(S, n)) ? fs.readFileSync(path.join(S, n), 'utf8').trim() : '';
  return { S, read, run: () => { fs.rmSync(path.join(S, 'calls'), { force: true }); const r = spawnSync('bash', { input: fs.readFileSync(SCRIPT), encoding: 'utf8', env: { PATH: S + ':/usr/bin:/bin', S, PAUSE: '0', HOME: S } }); return { code: r.status, log: r.stdout + r.stderr, calls: read('calls').split('\n') }; } };
}
const made = calls => calls.filter(c => /\b(create|create-oidc)\b/.test(c)).length;

test('makes the project, the robot account and the rule, and says the two lines', () => {
  const w = google(), r = w.run(); assert.equal(r.code, 0, r.log);
  assert.match(r.log, /^GOOGLE_PROVIDER: projects\/123456789\/locations\/global\/workloadIdentityPools\/github\/providers\/delara-medbilling$/m);
  assert.match(r.log, /^GOOGLE_ACCOUNT: fee-desk-publisher@fee-desk-publishing\.iam\.gserviceaccount\.com$/m);
  assert.equal(w.read('condition'), "assertion.repository_id == '1403597959' && assertion.environment == 'stores' && assertion.ref == 'refs/heads/main'");
  assert.equal(w.read('issuer'), 'https://token.actions.githubusercontent.com');
  assert.equal(w.read('may'), 'principalSet://iam.googleapis.com/projects/123456789/locations/global/workloadIdentityPools/github/attribute.repository_id/1403597959');
  assert.match(w.read('map'), /(^|,)attribute\.repository_id=assertion\.repository_id(,|$)/); assert.match(w.read('services'), /androidpublisher\.googleapis\.com/);
  assert.match(fs.readFileSync(STORES, 'utf8'), /\n {2}android:\n(?: {4}.*\n)* {4}environment: stores\n/, 'the workflow no longer runs in the environment that the rule names');
});
test('a second run makes nothing new and repairs the rule', () => {
  const w = google(); assert.equal(w.run().code, 0); fs.writeFileSync(path.join(w.S, 'condition'), 'true');
  const r = w.run(); assert.equal(r.code, 0, r.log); assert.equal(made(r.calls), 0, r.calls.join('\n')); assert.match(w.read('condition'), /1403597959/); assert.equal(w.read('may').split('\n').length, 1);
});
test('takes another name when the plain one belongs to somebody', () => { const r = google({ taken: 'fee-desk-publishing' }).run(); assert.equal(r.code, 0, r.log); assert.match(r.log, /^GOOGLE_ACCOUNT: fee-desk-publisher@fee-desk-publishing-\d{5}\.iam/m); });
test('stops with the reason', async t => {
  for (const [name, why, files] of [
    ['not authorized', /Was "Authorize" clicked\?/, { locked: '' }], ['terms to accept', /did not make the project\.[^]*Terms of Service/, { terms: '' }],
    ['the robot account has a key', /has a key, and it should have none/, { keys: 'projects/x/keys/1' }], ['somebody else may use it', /somebody else may use the robot account too/, { may: 'user:x@example.com\n' }],
  ]) await t.test(name, () => { const r = google(files).run(); assert.equal(r.code, 1, r.log); assert.match(r.log, why); assert.doesNotMatch(r.log, /DONE/); });
});
