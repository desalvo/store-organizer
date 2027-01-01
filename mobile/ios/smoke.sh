#!/usr/bin/env bash
set -euo pipefail
device=$(xcrun simctl list devices available -j | python3 -c '
import sys, json
print(next(d["udid"] for os,devices in json.load(sys.stdin)["devices"].items()
    if "iOS-" in os for d in devices if d["name"].startswith("iPhone")))')
xcrun simctl bootstatus "$device" -b
trap 'xcrun simctl shutdown "$device" || true' EXIT
app="$RUNNER_TEMP/out/Build/Products/Debug-iphonesimulator/StoreOrganizer.app"
xcrun simctl install "$device" "$app"
pid=$(xcrun simctl launch "$device" eu.desalvo.storeorganizer | awk '{print $NF}')
sleep 6
ps -p "$pid" -o comm= | grep -F 'StoreOrganizer'
xcrun simctl io "$device" screenshot "$RUNNER_TEMP/first-screen.png"
