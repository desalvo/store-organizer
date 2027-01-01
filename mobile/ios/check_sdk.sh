#!/usr/bin/env bash
# Use the stable toolchain from the Xcode runner for both build and cloud export.
set -euo pipefail
version=$(xcodebuild -version)
sdk=$(xcrun --sdk iphoneos --show-sdk-version)
printf '%s\niPhoneOS SDK %s\n' "$version" "$sdk"
if [[ ! "$version" =~ ^Xcode[[:space:]]+([0-9]+)([.]|[[:space:]]|$) ]] || (( BASH_REMATCH[1] < 27 )); then
  echo '::error::Xcode 27 or later is required for Store Organizer.'
  exit 1
fi
if [[ ! "$sdk" =~ ^([0-9]+)([.][0-9]+)*$ ]] || (( BASH_REMATCH[1] < 27 )); then
  echo '::error::Expected iOS SDK 27 or later. Check the selected Xcode installation.'
  exit 1
fi
