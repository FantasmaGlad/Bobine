#!/usr/bin/env bash
set -euo pipefail
flavor="${1:?flavor mobile or tv required}"
case "$flavor" in
  mobile) package=com.bobine.app ;;
  tv) package=com.bobine.app.tv ;;
  *) echo "Unknown flavor: $flavor" >&2; exit 2 ;;
esac
apk="${2:-android/app/build/outputs/apk/$flavor/debug/app-$flavor-debug.apk}"
logs=android-startup-logs
mkdir -p "$logs"
cleanup() {
  adb logcat -d -v threadtime > "$logs/logcat-$flavor.txt" || true
  adb shell dumpsys activity services "$package" > "$logs/services-$flavor.txt" || true
  adb exec-out screencap -p > "$logs/screen-$flavor.png" || true
  if [[ -n "${port:-}" ]]; then adb forward --remove "tcp:$port" || true; fi
}
[[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" == 1 ]] || {
  echo "A disposable Android emulator is required." >&2; exit 2;
}
check_native_binaries() {
  local abi native_dir hello
  abi=$(adb shell getprop ro.product.cpu.abi | tr -d '\r')
  if ! python3 "$(dirname "$0")/android_abis.py" "$flavor" | grep -qx "$abi"; then
    echo "ABI $abi is not a published ABI of $flavor: native binaries not required."
    return 0
  fi
  native_dir="$(dirname "$(adb shell pm path "$package" | tr -d '\r' | sed -n '1s/^package://p')")/lib/$abi"
  adb shell run-as "$package" "$native_dir/libffmpeg.so" -hide_banner -version > "$logs/ffmpeg-$flavor.txt"
  adb shell run-as "$package" "$native_dir/libffprobe.so" -hide_banner -version > "$logs/ffprobe-$flavor.txt"
  grep -q '^ffmpeg version' "$logs/ffmpeg-$flavor.txt"
  grep -q '^ffprobe version' "$logs/ffprobe-$flavor.txt"
  hello=$(printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"hello","params":{}}' | adb shell run-as "$package" "$native_dir/libbobine_media.so" | tr -d '\r' | head -n 1)
  python3 -c 'import json,sys; r=json.loads(sys.argv[1]); assert r["id"] == 1 and r["result"]["protocol_version"] == 1, r' "$hello"
  echo "APK $flavor: ffmpeg, ffprobe and bobine-media $abi run on the device."
}
trap cleanup EXIT
adb shell am force-stop com.bobine.app
adb shell am force-stop com.bobine.app.tv
adb uninstall "$package" || echo "No earlier installation of $package."
adb install --no-streaming -g "$apk"
adb logcat -c
adb shell am start -W -n "$package/com.bobine.app.MainActivity"
device_port=""
for _ in $(seq 1 120); do
  if [[ -z "$device_port" ]]; then
    device_port=$(adb shell "run-as $package cat files/backend-runtime.json" 2>/dev/null | tr -d '\r' | python3 -c 'import json,sys
try:
    print(int(json.load(sys.stdin)["port"]))
except Exception:
    pass' || true)
    if [[ -n "$device_port" ]]; then
      port=$(adb forward tcp:0 "tcp:$device_port")
      echo "The embedded server listens on port $device_port of the device."
    fi
  fi
  if [[ -n "${port:-}" ]] && curl --max-time 2 -fsS "http://127.0.0.1:$port/api/health" > "$logs/health-$flavor.json" 2>/dev/null; then
    python3 -c 'import json,sys; p=json.load(open(sys.argv[1])); assert p["status"] == "ok" and p["components"]["database"] == "ok", p' "$logs/health-$flavor.json"
    curl --max-time 10 -fsS "http://127.0.0.1:$port/api/settings" > "$logs/settings-$flavor.json"
    curl --max-time 10 -fsS "http://127.0.0.1:$port/" > "$logs/index-$flavor.html"
    grep -qi '<html' "$logs/index-$flavor.html"
    echo "APK $flavor: backend, SQLite, settings and frontend available."
    check_native_binaries
    exit 0
  fi
  sleep 2
done
if [[ -z "$device_port" ]]; then
  echo "The embedded server published no port (files/backend-runtime.json missing or unreadable)." >&2
fi
echo "The embedded server did not become ready in time." >&2
exit 1
