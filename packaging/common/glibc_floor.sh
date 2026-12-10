#!/usr/bin/env bash

BOBINE_GLIBC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bobine_glibc_declared() {
    local file="${BOBINE_MIN_GLIBC_FILE:-${BOBINE_GLIBC_DIR}/MIN_GLIBC}"
    tr -d '[:space:]' < "${file}"
    echo
}

bobine_glibc_required() {
    local tree="${1:?folder to scan}" required
    required="$(
        find "${tree}" -type f \( -perm -u+x -o -name '*.so*' \) -print0 \
        | xargs -0 -r grep -aoh -E 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' 2>/dev/null \
        | sed 's/^GLIBC_//' | sort -uV | tail -n1 || true
    )"
    echo "${required:-2.17}"
}

bobine_glibc_check() {
    local tree="${1:?folder to scan}" declared required highest
    declared="$(bobine_glibc_declared)"
    required="$(bobine_glibc_required "${tree}")"
    highest="$(printf '%s\n%s\n' "${required}" "${declared}" | sort -V | tail -n1)"
    if [ "${highest}" != "${declared}" ]; then
        echo "Error: the binaries require glibc >= ${required}, above the declared floor (${declared})." >&2
        echo "  Raise packaging/common/MIN_GLIBC and the documented list of supported distributions," >&2
        echo "  or build on an image with an older glibc (runs-on in ci.yml)." >&2
        return 1
    fi
    echo "${declared}"
}

bobine_deb_require_glibc() {
    local control="${1:?DEBIAN/control file}" floor="${2:?glibc floor}"
    if ! grep -q '^Depends: ' "${control}"; then
        echo "Error: ${control} has no Depends: line" >&2
        return 1
    fi
    sed -i "s/^Depends: /Depends: libc6 (>= ${floor}), /" "${control}"
}
