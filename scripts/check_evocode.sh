#!/usr/bin/env bash
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${EVOCODE_CONSOLE_PORT:-8010}"
FULL=0
[ "${1:-}" = "--full" ] && FULL=1
FAIL=0
say() { printf '%-36s %s\n' "$1" "$2"; }
check() { if [ "$2" = "200" ] || [ "$2" = "OK" ]; then say "$1" "OK"; else say "$1" "FAIL: $2"; FAIL=1; fi; }
check_full() { if [ "$FULL" = "1" ]; then check "$1" "$2"; else say "$1" "SKIP (history mode; use --full for live stack)"; fi; }

CONSOLE=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/health" || true)
check console_health "$CONSOLE"
for p in overview coding workflows evolution evaluation; do
  C=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/${p}" || true)
  check "page_${p}" "$C"
done
API=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/api/all" || true)
check api_all "$API"
check_full agent_canvas "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/canvas || true)"
check_full agent_server "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8001/health || true)"
check_full litellm_gateway "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://172.17.0.1:4001/health || true)"
if [ -f "$ROOT/skills/coder/current.json" ]; then
  V=$(python3 -c 'import json;print(json.load(open("'"$ROOT"'/skills/coder/current.json"))["version"])')
  say current_skill "v$V"
else
  say current_skill "FAIL: missing"; FAIL=1
fi
say model_calls_on_check "0 (HTTP/static only)"
echo
[ "$FAIL" -eq 0 ] && echo "CHECK_RESULT=PASS" || echo "CHECK_RESULT=FAIL"
exit "$FAIL"
