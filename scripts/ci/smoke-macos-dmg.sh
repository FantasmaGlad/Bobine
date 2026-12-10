#!/usr/bin/env bash
set -euo pipefail

dmg="${1:?path of the .dmg required}"
work="${2:?work folder required}"
arch="${3:?expected architecture required (arm64 or x86_64)}"
here="$(cd "$(dirname "$0")" && pwd)"
[[ -f "$dmg" ]] || { echo "dmg not found: $dmg" >&2; exit 2; }

mkdir -p "$work"
mount_point="$(mktemp -d "$work/mnt.XXXXXX")"
copy_dir="$(mktemp -d "$work/copie.XXXXXX")"
mounted=0
cleanup() {
  if (( mounted )); then
    hdiutil detach "$mount_point" || hdiutil detach -force "$mount_point" || true
  fi
}
trap cleanup EXIT

ls -l "$dmg"
hdiutil verify "$dmg"
hdiutil attach "$dmg" -readonly -nobrowse -noautoopen -mountpoint "$mount_point"
mounted=1

echo "=== Content of the mounted volume ==="
ls -la "$mount_point"
[[ -d "$mount_point/Bobine.app" ]] || { echo "Bobine.app missing from the dmg" >&2; exit 1; }
[[ -L "$mount_point/Applications" && "$(readlink "$mount_point/Applications")" == /Applications ]] || {
  echo "Applications link missing or wrong in the dmg" >&2; exit 1;
}

ditto "$mount_point/Bobine.app" "$copy_dir/Bobine.app"
backend="$copy_dir/Bobine.app/Contents/MacOS/BobineBackend"
for required in BobineBackend bobine-projector bobine-devices bobine-media; do
  [[ -x "$copy_dir/Bobine.app/Contents/MacOS/$required" ]] || { echo "Contents/MacOS/$required missing or not executable" >&2; exit 1; }
done
[[ -f "$copy_dir/Bobine.app/Contents/Resources/bobine.icns" ]] || { echo "bobine.icns missing from the copied bundle" >&2; exit 1; }
codesign --verify --deep --strict --verbose=1 "$copy_dir/Bobine.app"
"$here/check-macos-arch.sh" "$copy_dir/Bobine.app" "$arch"

mkdir -p "$work/bin"
ln -sf "$copy_dir/Bobine.app/Contents/MacOS/BobineTray" "$work/bin/bobine"
cli_version="$("$work/bin/bobine" --version)"
echo "bobine command: $cli_version"
[[ "$cli_version" == "bobine "* ]] || { echo "unexpected bobine --version: $cli_version" >&2; exit 1; }

"$here/smoke-macos-backend.sh" "$backend" --home "$work/home" --log-dir "$work/logs"

cleanup
mounted=0
if mount | grep -F -q "$mount_point"; then
  echo "The volume is still mounted after hdiutil detach: $mount_point" >&2
  exit 1
fi
echo "dmg mounted, copied, started and unmounted."
