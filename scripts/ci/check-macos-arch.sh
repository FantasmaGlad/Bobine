#!/usr/bin/env bash
set -euo pipefail

app="${1:?path of Bobine.app required}"
arch="${2:?expected architecture required (arm64 or x86_64)}"
[[ -d "$app/Contents/MacOS" ]] || { echo "Bundle not found: $app" >&2; exit 2; }

checked=0
while IFS= read -r -d '' file; do
  [[ "$(file -b "$file")" == *Mach-O* ]] || continue
  if ! lipo "$file" -verify_arch "$arch"; then
    echo "$file does not hold the architecture $arch: $(lipo -archs "$file")" >&2
    exit 1
  fi
  checked=$((checked + 1))
done < <(find "$app/Contents" -type f -print0)

for required in BobineBackend BobineTray bobine-projector bobine-devices bobine-media; do
  found="$(lipo -archs "$app/Contents/MacOS/$required")"
  [[ "$found" == "$arch" ]] || { echo "Contents/MacOS/$required: architecture $found, expected $arch" >&2; exit 1; }
done
(( checked > 20 )) || { echo "Only $checked Mach-O binaries found in $app" >&2; exit 1; }
echo "$checked binaires Mach-O contiennent $arch."
