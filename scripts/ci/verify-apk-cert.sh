#!/usr/bin/env bash
set -euo pipefail

apk="${1:?path of the APK}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
pinned="$(tr -d '[:space:]' < "${root}/android/signing-certificate.sha256" | tr 'A-F' 'a-f')"
apksigner="${BOBINE_ANDROID_BUILD_TOOLS:+${BOBINE_ANDROID_BUILD_TOOLS}/}apksigner"

[[ "${pinned}" =~ ^[0-9a-f]{64}$ ]] || { echo "::error::android/signing-certificate.sha256 illisible"; exit 1; }
[[ ! -e "${apk}.idsig" ]] || { echo "::error::${apk}.idsig present: sign with --v4-signing-enabled false"; exit 1; }
output="$("${apksigner}" verify --print-certs "${apk}")"
found="$(printf "%s\n" "${output}" | grep -oiE "certificate SHA-256 digest: *[0-9a-f]{64}" | grep -oiE "[0-9a-f]{64}$" | tr A-F a-f | sort -u)"
[[ -n "${found}" ]] || { echo "::error::no readable certificate in ${apk}"; exit 1; }
if [[ "${found}" != "${pinned}" ]]; then
    echo "::error::certificate of ${apk} (${found}) differs from the Bobine key (${pinned})"
    exit 1
fi
echo "${apk}: signed by the Bobine key (${pinned})"
