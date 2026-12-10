#!/usr/bin/env bash
set -euo pipefail
backend="${1:-/usr/lib/bobine/BobineBackend}"
port=1903
attempts="${BOBINE_SMOKE_ATTEMPTS:-30}"

[ -x "$backend" ] || { echo "Error: $backend is not executable." >&2; exit 1; }
command -v curl >/dev/null || { echo "Error: curl is required." >&2; exit 1; }
if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    echo "Error: port $port is already in use, the result would be misleading." >&2
    exit 1
fi

work="$(mktemp -d)"
pid=""
stop() {
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
        for _ in $(seq 1 10); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
        kill -9 "$pid" 2>/dev/null || true
    fi
    rm -rf "$work"
}
trap stop EXIT
mkdir -p "$work/home" "$work/data" "$work/config" "$work/cache"

echo "=== $backend: isolated start, port $port ==="
HOME="$work/home" XDG_DATA_HOME="$work/data" XDG_CONFIG_HOME="$work/config" XDG_CACHE_HOME="$work/cache" BOBINE_USE_XDG=1 \
    "$backend" > "$work/backend.log" 2>&1 &
pid=$!

for _ in $(seq 1 "$attempts"); do
    if ! kill -0 "$pid" 2>/dev/null; then
        wait "$pid" && code=0 || code=$?
        echo "Error: the backend stopped before answering (code $code)." >&2
        pid=""
        tail -n 100 "$work/backend.log" >&2
        exit 1
    fi
    status="$(curl -s -o "$work/health.json" -w '%{http_code}' --max-time 2 "http://127.0.0.1:$port/api/health" || true)"
    if [ "$status" = 200 ]; then
        echo "Installed backend ready: $(cat "$work/health.json")"
        exit 0
    fi
    sleep 1
done
echo "Error: no HTTP 200 on /api/health after $attempts attempts (last code: ${status:-none})." >&2
tail -n 100 "$work/backend.log" >&2
exit 1
