#!/usr/bin/env bash
set -euo pipefail
channel=$(sed -n 's/^channel = "\(.*\)"$/\1/p' "$(git rev-parse --show-toplevel)/rust-toolchain.toml")
if rustup toolchain list | grep -q "^$channel-"; then
  echo "Rust $channel already on the runner, its components unknown: removed before a clean installation."
  rustup toolchain uninstall "$channel"
fi
