#!/usr/bin/env bash
set -euo pipefail

exe="${1:?path of BobineBackend required}"
shift
home_dir=""
log_dir=""
attempts=20
port=""
while (( $# > 0 )); do
  case "$1" in
    --home) home_dir="${2:?}"; shift 2 ;;
    --log-dir) log_dir="${2:?}"; shift 2 ;;
    --attempts) attempts="${2:?}"; shift 2 ;;
    --port) port="${2:?}"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

exe="$(cd "$(dirname "$exe")" && pwd -P)/$(basename "$exe")"
[[ -x "$exe" ]] || { echo "Executable not found: $exe" >&2; exit 2; }
log_dir="${log_dir:-$(dirname "$exe")}"
mkdir -p "$log_dir"
log_dir="$(cd "$log_dir" && pwd -P)"
if [[ -n "$home_dir" ]]; then
  mkdir -p "$home_dir"
  home_dir="$(cd "$home_dir" && pwd -P)"
fi
err_log="$log_dir/backend_err.log"
out_log="$log_dir/backend_out.log"
rm -f "$err_log" "$out_log"

if [[ -z "$port" ]]; then
  port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("0.0.0.0", 0)); print(s.getsockname()[1])')"
fi
export BOBINE_PORT="$port" BOBINE_PORT_STRICT=1

listeners() { lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true; }
if [[ -n "$(listeners)" ]]; then
  echo "Port $port is already in use before starting $exe" >&2
  exit 1
fi

pid=""
stop_backend() {
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 10); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill -9 "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  for _ in $(seq 1 10); do [[ -z "$(listeners)" ]] && break; sleep 1; done
}
trap stop_backend EXIT

cd "$(dirname "$exe")"
if [[ -n "$home_dir" ]]; then
  HOME="$home_dir" "$exe" >"$out_log" 2>"$err_log" &
else
  "$exe" >"$out_log" 2>"$err_log" &
fi
pid=$!

ready=0
reason="no HTTP 200 answer after $attempts attempts"
for _ in $(seq 1 "$attempts"); do
  sleep 1
  if ! kill -0 "$pid" 2>/dev/null; then
    wait "$pid" && code=0 || code=$?
    reason="the process stopped (code $code) before answering"
    pid=""
    break
  fi
  if body="$(curl -sf --max-time 2 "http://127.0.0.1:$port/api/health" 2>/dev/null)"; then
    listener="$(listeners | head -n1)"
    if [[ "$listener" != "$pid" ]]; then
      reason="the answer does not come from the started process (listener $listener, started $pid)"
      break
    fi
    if [[ -n "$home_dir" ]]; then
      runtime_file="$home_dir/Library/Application Support/Bobine/backend-runtime.json"
      published="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["port"])' "$runtime_file" 2>/dev/null || true)"
      if [[ "$published" != "$port" ]]; then
        reason="the runtime file $runtime_file publishes '$published' instead of $port"
        break
      fi
    fi
    ready=1
    echo "Backend ready on port $port ($exe): $body"
    break
  fi
done

if [[ -n "$home_dir" ]]; then
  echo "=== Isolated data under $home_dir ==="
  find "$home_dir" -maxdepth 4 | head -n 40
fi
if (( ! ready )); then
  echo "=== Failure: $reason ==="
  echo "=== Backend stderr ==="; cat "$err_log" 2>/dev/null || true
  echo "=== Backend stdout ==="; cat "$out_log" 2>/dev/null || true
  exit 1
fi
