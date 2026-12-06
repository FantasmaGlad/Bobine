#!/usr/bin/env bash
set -euo pipefail

APK="${1:?chemin de la cible APK}"
FLAVOR="${2:?saveur mobile ou tv}"
mapfile -t ABIS < <(python3 "$(dirname "$0")/android_abis.py" "${FLAVOR}")
(( ${#ABIS[@]} > 0 )) || { echo "Aucune ABI déclarée pour ${FLAVOR}" >&2; exit 2; }

if [ -n "${BOBINE_ANDROID_BUILD_TOOLS:-}" ]; then
    AAPT2="${BOBINE_ANDROID_BUILD_TOOLS}/aapt2"
else
    BUILD_TOOLS="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["build_tools"])' "$(dirname "$0")/../../android/toolchain.json")"
    AAPT2="${ANDROID_HOME:?ANDROID_HOME requis}/build-tools/${BUILD_TOOLS}/aapt2"
fi
declared="$("${AAPT2}" dump badging "${APK}" | sed -n "s/^native-code: //p" | tr -d "'" | tr ' ' '\n' | sort)"
expected="$(printf '%s\n' "${ABIS[@]}" | sort)"

if [[ "${declared}" != "${expected}" ]]; then
    echo "::error::ABI de ${APK} : déclarées [$(echo "${declared}" | xargs)] ≠ attendues [$(echo "${expected}" | xargs)]"
    exit 1
fi

entries="$(unzip -Z1 "${APK}")"
for abi in "${ABIS[@]}"; do
    for lib in libpython3 libffmpeg.so libffprobe.so libbobine_media.so; do
        if ! grep -q "^lib/${abi}/${lib}" <<<"${entries}"; then
            echo "::error::${APK} : lib/${abi}/${lib}* absent"
            exit 1
        fi
    done
done
enforced=()
for abi in "${ABIS[@]}"; do
    [[ "${abi}" == armeabi-v7a ]] || enforced+=(--enforce-abi "${abi}")
done
python3 "$(dirname "$0")/check-elf-alignment.py" --apk "${APK}" "${enforced[@]}"
echo "${APK} : ABI [$(echo "${declared}" | xargs)] avec ses binaires embarqués."
