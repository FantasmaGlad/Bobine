#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
family="${1:?deb or rpm}"; file="${2:?package file}"
[ -f "$file" ] || { echo "Error: $file not found." >&2; exit 2; }
. "$root/scripts/ci/container-images.sh"
floor="$(tr -d '[:space:]' < "$root/packaging/common/MIN_GLIBC")"
engine="${CONTAINER_ENGINE:-docker}"

case "$family" in
    deb)
        images=("$DEBIAN12_IMAGE" "$UBUNTU2204_IMAGE")
        expected="libc6 (>= $floor)"
        prepare='apt-get update -qq >/dev/null'
        install='DEBIAN_FRONTEND=noninteractive apt-get install -y "$1"'
        installed='dpkg-query -W bobine'
        ;;
    rpm)
        images=("$ALMA9_IMAGE")
        expected="glibc >= $floor"
        prepare='true'
        install='rpm -U --test "$1"'
        installed='rpm -q bobine'
        ;;
    *) echo "Error: unknown family ($family)." >&2; exit 2 ;;
esac

inner='
echo "Image: $(. /etc/os-release; echo "$PRETTY_NAME"), $(ldd --version | head -n1), architecture $(uname -m)"
ready=0
for attempt in 1 2 3; do
    if '"$prepare"'; then ready=1; break; fi
    echo "Package mirror unreachable, attempt $attempt/3." >&2
done
[ "$ready" -eq 1 ] || { echo "ERROR: package mirror unreachable." >&2; exit 1; }
if '"$install"' > /tmp/install.out 2>&1; then
    cat /tmp/install.out
    echo; echo "ERROR: the package was installed although the glibc of this image is older than $3." >&2
    exit 1
fi
cat /tmp/install.out
if ! grep -qF -- "$2" /tmp/install.out; then
    echo "ERROR: refused for another reason: '$2' is missing from the output." >&2
    exit 1
fi
if '"$installed"' >/dev/null 2>&1; then
    echo "ERROR: the package is installed despite the refusal." >&2
    exit 1
fi
echo "Expected refusal: '$2'."
'
status=0
for image in "${images[@]}"; do
    echo "=== $family on $image ==="
    pulled=0
    for attempt in 1 2 3; do
        if timeout 600 "$engine" pull -q "$image" >/dev/null; then pulled=1; break; fi
        echo "Image registry unreachable for $image, attempt $attempt/3." >&2
    done
    [ "$pulled" -eq 1 ] || { status=1; continue; }
    timeout 600 "$engine" run --rm -v "$(cd "$(dirname "$file")" && pwd):/pkg:ro" "$image" \
        bash -c "$inner" -- "/pkg/$(basename "$file")" "$expected" "$floor" || status=1
done
exit "$status"
