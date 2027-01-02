#!/usr/bin/env bash
# Disposable GitHub-hosted Linux runner. Install the debug APK and the isolated instrumentation APK.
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
# The launcher, keyguard and package manager may still be starting when
# sys.boot_completed changes. Stabilise only this disposable emulator.
adb shell svc power stayon true
adb shell settings put system screen_off_timeout 600000
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell input keyevent KEYCODE_HOME
adb install dist/*.apk
adb install -t app/build/outputs/apk/androidTest/debug/*.apk
package=eu.desalvo.storeorganizer
component="$package/eu.desalvo.store.StoreActivity"
dump="$RUNNER_TEMP/store-prompt.xml"
check_crash() {
  if adb logcat -b crash -d | grep -F "Process: $package," >/dev/null; then
    echo "::error::Store Organizer crashed before showing the server prompt"
    adb logcat -d -s AndroidRuntime:E
    exit 1
  fi
}
adb shell am start -W -n "$component"
for i in {1..15}; do
  check_crash
  adb shell rm -f /sdcard/screen.xml
  if adb shell uiautomator dump /sdcard/screen.xml &&
     adb exec-out cat /sdcard/screen.xml > "$dump" && python3 check_prompt.py "$dump"; then
    check_crash
    echo "Native Server Setup and WebView visible"
    adb shell am force-stop "$package"
    adb shell wm dismiss-keyguard
    python3 check_mobile.py
    check_crash
    exit 0
  fi
  adb shell dumpsys window windows | grep -E 'mCurrentFocus|mFocusedApp' || true
  if (( i == 3 || i == 8 )); then
    # Recover foreground focus after first-boot system windows. Never accept
    # another app's URL field and never retry an application crash.
    adb shell input keyevent KEYCODE_WAKEUP
    adb shell wm dismiss-keyguard
    adb shell input keyevent KEYCODE_HOME
    adb shell am start -W -n "$component"
  fi
  sleep 2
done
check_crash
echo "::error::No visible WebView and native Server Setup in a fresh UI dump"
exit 1
