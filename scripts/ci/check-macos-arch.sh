#!/usr/bin/env bash
set -euo pipefail

app="${1:?chemin de Bobine.app requis}"
arch="${2:?architecture attendue requise (arm64 ou x86_64)}"
[[ -d "$app/Contents/MacOS" ]] || { echo "Bundle introuvable : $app" >&2; exit 2; }

checked=0
while IFS= read -r -d '' file; do
  [[ "$(file -b "$file")" == *Mach-O* ]] || continue
  if ! lipo "$file" -verify_arch "$arch"; then
    echo "$file ne contient pas l'architecture $arch : $(lipo -archs "$file")" >&2
    exit 1
  fi
  checked=$((checked + 1))
done < <(find "$app/Contents" -type f -print0)

for required in BobineBackend BobineTray bobine-projector bobine-devices bobine-media; do
  found="$(lipo -archs "$app/Contents/MacOS/$required")"
  [[ "$found" == "$arch" ]] || { echo "Contents/MacOS/$required : architecture $found, attendue $arch" >&2; exit 1; }
done
(( checked > 20 )) || { echo "Seulement $checked binaires Mach-O trouvés dans $app" >&2; exit 1; }
echo "$checked binaires Mach-O contiennent $arch."
