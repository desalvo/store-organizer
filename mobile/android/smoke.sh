#!/usr/bin/env bash
# Disposable GitHub-hosted Linux runner. Only the local debug APK is installed.
set -euo pipefail
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
sdkmanager "platform-tools" "emulator" "system-images;android-35;google_apis;x86_64" >/dev/null
sudo chown "$(id -u)" /dev/kvm
echo no | avdmanager create avd --force -n phone -k 'system-images;android-35;google_apis;x86_64'
emulator -avd phone -no-window -no-snapshot -no-boot-anim -no-audio -gpu swiftshader_indirect -camera-back none >"$RUNNER_TEMP/emulator.log" 2>&1 &
emu=$!
trap 'kill "$emu" 2>/dev/null || true' EXIT
timeout 240 bash -c 'until adb shell getprop sys.boot_completed 2>/dev/null | grep -q 1; do sleep 3; done' || {
  tail -50 "$RUNNER_TEMP/emulator.log"
  exit 1
}
adb shell input keyevent 82
adb install dist/*.apk
adb shell am start -W -n eu.desalvo.storeorganizer/eu.desalvo.store.StoreActivity
for i in {1..10}; do
  if adb shell uiautomator dump /sdcard/screen.xml && adb shell cat /sdcard/screen.xml | grep -F 'https://' >/dev/null; then
    echo "Store Organizer HTTPS prompt visible"
    exit 0
  fi
  sleep 2
done
adb logcat -d -s AndroidRuntime:E
exit 1
