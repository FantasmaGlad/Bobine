#!/usr/bin/env bash
set -euo pipefail
cache="${1:?dossier de cache des paquets .deb}"
shift
cache="$(realpath -m "$cache")"
case "$cache" in
  "$HOME"/?*) ;;
  *) echo "cache apt refusé hors du dossier personnel : $cache" >&2; exit 2 ;;
esac
mkdir -p "$cache/partial"
"$(dirname "$0")/apt-update.sh" -qq
# shellcheck disable=SC2086
sudo apt-get ${APT_OPTIONS:-} install -y --no-install-recommends \
  -o Dir::Cache::Archives="$cache" -o APT::Keep-Downloaded-Packages=true "$@"
sudo chown -R "$(id -u):$(id -g)" "$cache"
