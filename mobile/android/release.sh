#!/usr/bin/env bash
# Sign locally with an existing key. Passwords are read by the signing tools only.
set -euo pipefail
umask 077
: "${ANDROID_HOME:?}" "${SO_ANDROID_KEYSTORE:?}" "${SO_ANDROID_KEY_ALIAS:?}"
: "${SO_ANDROID_STORE_PASSWORD:?}" "${SO_ANDROID_KEY_PASSWORD:?}" "${1:?new absolute output directory}"
[[ "$1" == /* && "$SO_ANDROID_KEYSTORE" == /* && -f "$SO_ANDROID_KEYSTORE" && ! -e "$1" ]]
out=$1
cd "$(dirname "$0")"
sdk="$ANDROID_HOME/build-tools/35.0.0"
[[ -x "$sdk/apksigner" && -x "$sdk/zipalign" ]]
python3 ../text.py
env -u SO_ANDROID_STORE_PASSWORD -u SO_ANDROID_KEY_PASSWORD gradle --no-daemon :app:assembleRelease :app:bundleRelease
apk=app/build/outputs/apk/release/app-release-unsigned.apk
bundle=app/build/outputs/bundle/release/app-release.aab
test -s "$apk" && test -s "$bundle"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
"$sdk/zipalign" -f -P 16 4 "$apk" "$temp/aligned.apk"
"$sdk/apksigner" sign --ks "$SO_ANDROID_KEYSTORE" --ks-key-alias "$SO_ANDROID_KEY_ALIAS" \
  --ks-pass env:SO_ANDROID_STORE_PASSWORD --key-pass env:SO_ANDROID_KEY_PASSWORD \
  --out "$temp/StoreOrganizer.apk" "$temp/aligned.apk"
jarsigner -keystore "$SO_ANDROID_KEYSTORE" -storepass:env SO_ANDROID_STORE_PASSWORD \
  -keypass:env SO_ANDROID_KEY_PASSWORD -signedjar "$temp/StoreOrganizer.aab" "$bundle" "$SO_ANDROID_KEY_ALIAS"
keytool -exportcert -keystore "$SO_ANDROID_KEYSTORE" -storepass:env SO_ANDROID_STORE_PASSWORD \
  -alias "$SO_ANDROID_KEY_ALIAS" -file "$temp/signing.der"
cd "$temp"
fingerprint=$(openssl dgst -sha256 signing.der | awk '{print $NF}')
"$sdk/apksigner" verify --print-certs StoreOrganizer.apk > apk-cert
grep -Fiq "certificate SHA-256 digest: $fingerprint" apk-cert
jarsigner -J-Duser.language=en -verify StoreOrganizer.aab > verified
grep -Fq 'jar verified.' verified
keytool -J-Duser.language=en -printcert -jarfile StoreOrganizer.aab > bundle-cert
tr -d ':' < bundle-cert | grep -Fi "$fingerprint" >/dev/null
mkdir "$out"
cp StoreOrganizer.apk StoreOrganizer.aab "$out"
cd "$out"
shasum -a 256 StoreOrganizer.apk StoreOrganizer.aab > SHA256SUMS
echo "Verified APK and AAB with the selected certificate."
