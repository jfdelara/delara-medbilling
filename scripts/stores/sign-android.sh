#!/bin/bash
# Signs an Android bundle with the Medibrisa upload key and makes sure that it is the key Google knows: sign-android.sh UNSIGNED.aab SIGNED.aab
# ANDROID_UPLOAD_KEY (the .p12 file as base64) and ANDROID_UPLOAD_PASSWORD come from the encrypted secrets of the environment "stores".
# GitHub shows this log to everybody: never print the key or the password.
set -euo pipefail
KNOWN="${KNOWN_SHA1:-C6:38:C6:A1:7B:4C:EE:16:0E:1B:43:43:95:D4:1C:38:8A:53:FA:32}"   # Play Console > Protected with Play > App signing
stop() { echo "STOP: $1"; exit 2; }
[ -n "${ANDROID_UPLOAD_KEY:-}" ] && [ -n "${ANDROID_UPLOAD_PASSWORD:-}" ] || stop "the Android key is not stored here yet"
[ -f "$1" ] || stop "no file to sign"
! unzip -l "$1" | grep -qE ' META-INF/[^/]+\.(SF|RSA|DSA|EC)$' || stop "the file is signed already"
umask 077; DIR="$(mktemp -d)"; trap 'rm -rf "$DIR"' EXIT
printf %s "$ANDROID_UPLOAD_KEY" | base64 -d > "$DIR/key.p12" 2>/dev/null || stop "the stored key is not base64"
jarsigner -keystore "$DIR/key.p12" -storetype PKCS12 -storepass:env ANDROID_UPLOAD_PASSWORD -sigalg SHA256withRSA -digestalg SHA-256 -signedjar "$DIR/signed.aab" "$1" upload > "$DIR/log" 2>&1 ||
  stop "signing did not work: $(grep -m1 -i 'error' "$DIR/log" || echo 'no reason given')"
jarsigner -verify "$DIR/signed.aab" 2>/dev/null | grep -q '^jar verified' || stop "the signature does not hold"
GOT="$(keytool -printcert -jarfile "$DIR/signed.aab" 2>/dev/null | sed -n 's/^[[:space:]]*SHA1: //p' | head -1)"
[ "$GOT" = "$KNOWN" ] || stop "signed with a key that Google does not know (${GOT:-none})"
mv "$DIR/signed.aab" "$2"
echo "signed with the upload key that Google knows"
