#!/bin/bash
# Google's side of "Phone apps to the stores", needed once. Google Cloud then believes GitHub when it vouches for the store workflow, so no key is stored.
# Run it in Google Cloud Shell (https://shell.cloud.google.com/?show=terminal), signed in with any Google account of the owner:
#
#   curl -fsSL https://raw.githubusercontent.com/jfdelara/delara-medbilling/main/scripts/stores/google-side.sh | bash
#
# It makes a Google Cloud project of its own, a robot account that may do nothing there, and one rule: only a job in the environment "stores" of this
# repository, on the branch main, may borrow that account. What it may do with the app is decided in Play Console, where its address is invited for Fee Desk only.
# It costs nothing: no billing account, and nothing that runs. A second run adds what is missing and changes nothing else.
# To take it back: remove the account in Play Console > Users and permissions, and delete the project.
set -uo pipefail
NAME='Fee Desk publishing'; LABEL=fee-desk-publishing; ROBOT=fee-desk-publisher; POOL=github; DOOR=delara-medbilling
REPO=1403597959   # jfdelara/delara-medbilling: unlike the name, this number can never pass to somebody else
ISSUER=https://token.actions.githubusercontent.com
MAP='google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.environment=assertion.environment,attribute.ref=assertion.ref'
ONLY="assertion.repository_id == '$REPO' && assertion.environment == 'stores' && assertion.ref == 'refs/heads/main'"

T="$(mktemp -d)" || exit 1; trap 'rm -rf "$T"' EXIT
g() { gcloud --quiet "$@" < /dev/null; }   # never waits for an answer, and never reads the rest of this file
ok() { printf '  ok    %s\n' "$1"; }
stop() { printf '\n  STOP  %s\n%s\n        Nothing is broken. Tell Claude what this says.\n\n' "$1" "$(grep -m3 -iE 'error|terms|quota|billing|denied' "$T/said" 2>/dev/null | cut -c1-300 | sed 's/^/        /')"; exit 1; }
again() { local i; for i in 1 2 3 4 5 6; do "$@" > "$T/said" 2>&1 && return 0; sleep "${PAUSE:-10}"; done; return 1; }   # Google needs a moment to know what was just made
printf '\nMedibrisa Fee Desk: Google learns to trust the store workflow on GitHub\n\n'

command -v gcloud > /dev/null || stop "this is not Google Cloud Shell: gcloud is missing."
P="$(g projects list --filter="labels.use=$LABEL AND lifecycleState=ACTIVE" --format='value(projectId)' 2> "$T/said")" || stop "Google does not answer for this account. Was \"Authorize\" clicked?"
P="${P%%$'\n'*}"
if [ -z "$P" ]; then
  for id in "$LABEL" "$LABEL-$((RANDOM % 90000 + 10000))"; do   # the plain name may belong to somebody
    g projects create "$id" --name="$NAME" --labels="use=$LABEL" --no-enable-cloud-apis > "$T/said" 2>&1 && { P="$id"; break; }
  done
fi
[ -n "$P" ] || stop "Google did not make the project."
again g projects describe "$P" || stop "Google does not find the project $P."
N="$(g projects describe "$P" --format='value(projectNumber)' 2> "$T/said")"; [[ "$N" =~ ^[0-9]+$ ]] || stop "the project $P has no number."
ok "project $P"

again g services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com cloudresourcemanager.googleapis.com androidpublisher.googleapis.com --project="$P" ||
  stop "Google did not switch on the services."
ok "the five services it needs"

A="$ROBOT@$P.iam.gserviceaccount.com"
g iam service-accounts describe "$A" --project="$P" > /dev/null 2>&1 ||
  again g iam service-accounts create "$ROBOT" --display-name='Fee Desk publisher (GitHub)' --project="$P" || stop "Google did not make the robot account."
ok "robot account $A"

IN=(--location=global --project="$P")
g iam workload-identity-pools describe "$POOL" "${IN[@]}" > /dev/null 2>&1 ||
  again g iam workload-identity-pools create "$POOL" --display-name=GitHub "${IN[@]}" || stop "Google did not make the group for GitHub."
IN+=(--workload-identity-pool="$POOL"); VERB=create-oidc; g iam workload-identity-pools providers describe "$DOOR" "${IN[@]}" > /dev/null 2>&1 && VERB=update-oidc
again g iam workload-identity-pools providers "$VERB" "$DOOR" --issuer-uri="$ISSUER" --attribute-mapping="$MAP" --attribute-condition="$ONLY" "${IN[@]}" ||
  stop "Google did not take the rule for GitHub."
[ "$(g iam workload-identity-pools providers describe "$DOOR" "${IN[@]}" --format='value(attributeCondition)' 2> "$T/said")" = "$ONLY" ] || stop "the rule for GitHub is not saved as it was sent."
ok "GitHub is believed only for this repository, its environment \"stores\" and the branch main"

WHO="principalSet://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/$POOL/attribute.repository_id/$REPO"
again g iam service-accounts add-iam-policy-binding "$A" --role=roles/iam.workloadIdentityUser --member="$WHO" --project="$P" || stop "GitHub may not borrow the robot account."
MAY="$(g iam service-accounts get-iam-policy "$A" --project="$P" --flatten='bindings[].members[]' --format='value(bindings.members)' 2> "$T/said")"
[ "$MAY" = "$WHO" ] || stop "somebody else may use the robot account too: $MAY"
KEYS="$(g iam service-accounts keys list --iam-account="$A" --managed-by=user --project="$P" --format='value(name)' 2> "$T/said")" || stop "Google does not say whether the robot account has keys."
[ -z "$KEYS" ] || stop "the robot account has a key, and it should have none."
ok "only that workflow may borrow the robot account, and it has no key"

cat <<END

DONE. These two lines go into .github/workflows/stores.yml (they are not secret):

GOOGLE_PROVIDER: projects/$N/locations/global/workloadIdentityPools/$POOL/providers/$DOOR
GOOGLE_ACCOUNT: $A

Then in Play Console > Users and permissions > Invite new users: that address, under App permissions only Fee Desk, with
"View app information (read-only)", "Release to production, exclude devices, and use Play App Signing" and "Release apps to testing tracks".

END
