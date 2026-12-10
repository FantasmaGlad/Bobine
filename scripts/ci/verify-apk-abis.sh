#!/usr/bin/env bash
set -euo pipefail

APK="${1:?path of the APK}"
FLAVOR="${2:?flavor mobile or tv}"
mapfile -t ABIS < <(python3 "$(dirname "$0")/android_abis.py" "${FLAVOR}")
(( ${#ABIS[@]} > 0 )) || { echo "No ABI declared for ${FLAVOR}" >&2; exit 2; }

if [ -n "${BOBINE_ANDROID_BUILD_TOOLS:-}" ]; then
    AAPT2="${BOBINE_ANDROID_BUILD_TOOLS}/aapt2"
else
    BUILD_TOOLS="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["build_tools"])' "$(dirname "$0")/../../android/toolchain.json")"
    AAPT2="${ANDROID_HOME:?ANDROID_HOME required}/build-tools/${BUILD_TOOLS}/aapt2"
fi
declared="$("${AAPT2}" dump badging "${APK}" | sed -n "s/^native-code: //p" | tr -d "'" | tr ' ' '\n' | sort)"
expected="$(printf '%s\n' "${ABIS[@]}" | sort)"

if [[ "${declared}" != "${expected}" ]]; then
    echo "::error::ABIs of ${APK}: declared [$(echo "${declared}" | xargs)], expected [$(echo "${expected}" | xargs)]"
    exit 1
fi

entries="$(unzip -Z1 "${APK}")"
for abi in "${ABIS[@]}"; do
    for lib in libpython3 libffmpeg.so libffprobe.so libbobine_media.so; do
        if ! grep -q "^lib/${abi}/${lib}" <<<"${entries}"; then
            echo "::error::${APK}: lib/${abi}/${lib}* missing"
            exit 1
        fi
    done
done
enforced=()
for abi in "${ABIS[@]}"; do
    [[ "${abi}" == armeabi-v7a ]] || enforced+=(--enforce-abi "${abi}")
done
python3 "$(dirname "$0")/check-elf-alignment.py" --apk "${APK}" "${enforced[@]}"
echo "${APK}: ABIs [$(echo "${declared}" | xargs)] with their bundled binaries."
