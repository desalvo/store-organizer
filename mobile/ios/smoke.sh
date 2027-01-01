#!/usr/bin/env bash
# Exercise the actual prompt and export the same simulator product after it passes.
set -euo pipefail
device=$(xcrun simctl list devices available -j | python3 -c '
import sys, json
devices = json.load(sys.stdin)["devices"]
for os in sorted(devices,reverse=True):
    for d in devices[os]:
        if "iOS-" in os and d["name"].startswith("iPhone"):
            print(d["udid"])
            sys.exit(0)
sys.exit("No iPhone simulator available")')
echo "Testing on iPhone simulator $device"
xcrun simctl bootstatus "$device" -b
trap 'xcrun simctl shutdown "$device" || true' EXIT
xcrun simctl uninstall "$device" eu.desalvo.storeorganizer 2>/dev/null || true
args=(-project StoreOrganizer.xcodeproj -scheme StoreOrganizer -configuration Debug
      -derivedDataPath "$RUNNER_TEMP/simulator" -destination "platform=iOS Simulator,id=$device"
      -parallel-testing-enabled NO -destination-timeout 180)
xcodebuild "${args[@]}" CODE_SIGN_IDENTITY="-" ENABLE_DEBUG_DYLIB=NO ONLY_ACTIVE_ARCH=NO build-for-testing
app="$RUNNER_TEMP/simulator/Build/Products/Debug-iphonesimulator/StoreOrganizer.app"
codesign --verify --deep --strict "$app"
xcodebuild "${args[@]}" -only-testing:StoreOrganizerUITests/ServerTests \
  -resultBundlePath "$RUNNER_TEMP/mobile-tests.xcresult" test-without-building | tee "$RUNNER_TEMP/ui-test.log"
grep -E 'testAddressEntryRequiresHTTPS.*passed' "$RUNNER_TEMP/ui-test.log"
ditto -c -k --keepParent "$app" dist/StoreOrganizer-iphonesimulator.zip
cd dist
shasum -a 256 *.zip > SHA256SUMS
