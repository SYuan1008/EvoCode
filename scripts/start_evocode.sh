#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${EVOCODE_CONSOLE_PORT:-8010}"
RUNTIME="$ROOT/.runtime/v4-p0"
PIDFILE="$RUNTIME/console.pid"
LOG="$RUNTIME/console.log"
mkdir -p "$RUNTIME"

need() { command -v "$1" >/dev/null 2>&1 || { echo "ERROR: missing $1" >&2; exit 2; }; }
need python3
need curl

if curl --noproxy '*' -s "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
  echo "EvoCode console already running: http://127.0.0.1:${PORT}/"
  exit 0
fi
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "Stale console process is still alive; stop it first: $PIDFILE" >&2
  exit 3
fi

for p in 8000 8001 4000; do
  if ! curl --noproxy '*' -s -o /dev/null "http://127.0.0.1:${p}" 2>/dev/null; then
    echo "WARN: local dependency on port ${p} did not answer; historical console still works." >&2
  fi
done

nohup python3 "$ROOT/apps/evocode_console/server.py" --host 127.0.0.1 --port "$PORT" >"$LOG" 2>&1 &
echo $! > "$PIDFILE"
for _ in $(seq 1 40); do
  if curl --noproxy '*' -s "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    echo "EvoCode console: http://127.0.0.1:${PORT}/"
    echo "  Overview:       http://127.0.0.1:${PORT}/overview"
    echo "  Coding Agent:   http://127.0.0.1:${PORT}/coding"
    echo "  Multi-Agent:    http://127.0.0.1:${PORT}/workflows"
    echo "  Self-Evolution: http://127.0.0.1:${PORT}/evolution"
    echo "  Evaluation:     http://127.0.0.1:${PORT}/evaluation"
    echo "Real model calls on start: 0"
    exit 0
  fi
  sleep 1
done
echo "ERROR: console did not become healthy; see $LOG" >&2
tail -30 "$LOG" >&2 || true
exit 4
