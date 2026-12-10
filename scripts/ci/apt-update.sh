#!/usr/bin/env bash
set -euo pipefail
root="${APT_SYSROOT:-}"
sources="$root/etc/apt/sources.list.d/ubuntu.sources"
template="$root/etc/cloud/templates/sources.list.ubuntu.deb822.tmpl"
# actions/runner-images#15501: some hosted runners boot with an empty ubuntu.sources
if [ -e "$sources" ] && [ ! -s "$sources" ]; then
  if [ ! -s "$template" ]; then
    echo "::error::$sources is empty and $template cannot restore it" >&2
    exit 1
  fi
  echo "::warning::$sources was empty, restored from $template"
  sudo cp "$template" "$sources"
fi
# shellcheck disable=SC2086 # APT_OPTIONS is a list of options
sudo apt-get ${APT_OPTIONS:-} update "$@"
