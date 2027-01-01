#!/usr/bin/env bash
# Exercise real signing with a disposable test identity. No credentials or signed outputs in dist.
set -euo pipefail
umask 077
workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT
export SO_ANDROID_KEYSTORE="$workspace/lab.jks" SO_ANDROID_KEY_ALIAS=temporary
SO_ANDROID_STORE_PASSWORD=$(openssl rand -hex 24)
export SO_ANDROID_STORE_PASSWORD SO_ANDROID_KEY_PASSWORD="$SO_ANDROID_STORE_PASSWORD"
keytool -genkeypair -alias "$SO_ANDROID_KEY_ALIAS" -keystore "$SO_ANDROID_KEYSTORE" \
  -keyalg RSA -keysize 2048 -validity 2 -dname 'CN=Store Organizer CI' \
  -storepass:env SO_ANDROID_STORE_PASSWORD -keypass:env SO_ANDROID_KEY_PASSWORD
bash release.sh "$workspace/verified"
(cd "$workspace/verified" && shasum -a 256 -c SHA256SUMS)
