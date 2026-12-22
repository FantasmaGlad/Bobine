#!/usr/bin/env bash
set -euo pipefail
bundle="$1"
for text in NOTICE.md Bobine-MIT.txt GPL-3.0.txt LGPL-2.1.txt LGPL-3.0.txt MPL-2.0.txt; do
    test -s "$bundle/frontend/out/licenses/$text" || { echo "Missing license text: $text" >&2; exit 1; }
done
if [ -n "$(find "$bundle" -name '*readline*' -print -quit)" ]; then
    echo "GNU Readline (GPL-3.0) is bundled again: exclude the readline module." >&2
    exit 1
fi
echo "License texts present, GNU Readline absent."
