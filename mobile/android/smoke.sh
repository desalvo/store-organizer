#!/usr/bin/env bash
# Disposable GitHub-hosted Linux runner. Only the local debug APK is installed.
set -euo pipefail
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
# Use one explicit directory for both the JVM command-line tools and the native emulator.
export ANDROID_USER_HOME="$HOME/.android"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
unset ANDROID_SDK_HOME
mkdir -p "$ANDROID_AVD_HOME"
image='system-images;android-35;google_apis;x86_64'
sdkmanager "platform-tools" "emulator" "$image" >/dev/null
sudo chown "$(id -u)" /dev/kvm
echo no | avdmanager create avd --force --name phone --package "$image" \
  --path "$ANDROID_AVD_HOME/phone.avd" --device pixel_6
test -s "$ANDROID_AVD_HOME/phone.ini"
test -s "$ANDROID_AVD_HOME/phone.avd/config.ini"
emulator -list-avds | grep -Fx phone
adb start-server
emulator -avd phone -no-window -no-snapshot -no-boot-anim -no-audio -gpu swiftshader -camera-back none >"$RUNNER_TEMP/emulator.log" 2>&1 &
emu=$!
trap 'kill "$emu" 2>/dev/null || true' EXIT
deadline=$((SECONDS+300))
until adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' | grep -Fxq 1; do
  if ! kill -0 "$emu" 2>/dev/null || (( SECONDS >= deadline )); then
    tail -50 "$RUNNER_TEMP/emulator.log"
    exit 1
  fi
  sleep 3
done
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
