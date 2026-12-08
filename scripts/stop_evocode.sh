#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${EVOCODE_CONSOLE_PORT:-8010}"
RUNTIME="$ROOT/.runtime/v4-p0"
PIDFILE="$RUNTIME/console.pid"

if [ -f "$PIDFILE" ]; then
  PID="$(cat "$PIDFILE" 2>/dev/null || true)"
  if [ -n "${PID:-}" ] && kill -0 "$PID" 2>/dev/null; then
    kill "$PID" || true
    for _ in $(seq 1 20); do
      kill -0 "$PID" 2>/dev/null || break
      sleep 1
    done
    echo "EvoCode console stopped (pid $PID)."
  else
    echo "No live console process in $PIDFILE."
  fi
  rm -f "$PIDFILE"
else
  echo "No console pid file; nothing to stop."
fi
echo "Historical artifacts, conversations, SkillStore and logs were not deleted."
echo "The official Canvas / Agent Server / Gateway are left running; use scripts/stop_demo.sh (root) to stop them."
