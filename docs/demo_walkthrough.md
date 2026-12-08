# EvoCode Live Web Demo Walkthrough

## Final status

| Item | Status |
| - | - |
| `WEB_INITIATED_AGENT_RUN` | **PASS** |
| `REAL_AGENT_BUGFIX` | **PASS** — 8/8 |
| `WEB_HISTORY_PERSISTENCE` | **PASS** — refresh keeps the full conversation |
| `WEB_REPLAY_AFTER_RUNTIME_STOP` | **PASS** — runtime `missing`, history still visible |
| `KEY_REVOKED` | **PASS** — post-revoke 401 |
| `DEMO_REPRODUCIBLE` | **PASS** |
| `SECURITY` | **PASS** |

Live conversation: `6d62b508-9778-4bfb-a83e-3e4d047f6c98`  
Execution container: `9973d9ca108b` (stopped; the UI may auto-resume a new one because
`can_resume:true`; no model call occurs on resume).

## 1. Start

```powershell
cd E:\WSYPoject\MyAgents\EvoCode
.\scripts\start_demo.ps1
```

This starts:

- Agent Canvas `127.0.0.1:8000`;
- P1A Agent Server `127.0.0.1:8001`, `conversation_runtime=docker`;
- LiteLLM gateway `127.0.0.1:4000` / nginx `172.17.0.1:4001`;
- PostgreSQL, fake upstream, and the **read-only fixture HTTP server**
  `172.17.0.1:19000` used to clone the disposable repository into isolated
  workspaces.

No model is called by startup.

```bash
wsl -d Ubuntu -u root -- bash <repo-root>/scripts/check_demo.sh
# CHECK_RESULT=PASS
```

## 2. Canvas backend and model profile

1. Open <http://127.0.0.1:8000/canvas>.
2. Backend switcher → **Manage Backends** → `http://127.0.0.1:8001`,
   API key from `.runtime/p1a-api-key`.
3. Select **P1A Docker Runtime**.
4. LLM profile `evocode-deepseek`:
   - model `openai/evocode-deepseek`;
   - base URL `http://host.docker.internal:4001/v1`;
   - a short-lived virtual key from the LiteLLM admin API;
   - `reasoning_effort=none`, native tool calling, `autotitle=false`.

The P1A backend uses **isolated workspaces**. Canvas cannot attach host
folders ("Host folders and projects cannot be attached"). The live run
therefore used an isolated `/workspace` and the agent cloned the disposable
fixture from the read-only HTTP server.

## 3. Show the completed live run (no cost)

Open `Conversation 6d62b` in Canvas. It displays:

- the original task (clone + fix 0%/100%);
- `Skill Ready`, `Ran 2 commands` (clone/read);
- `Made an edit, ran a command` (edit + unittest);
- the final answer:

> 修复完成。修改文件：`shopcart/pricing.py`（仅 1 处，1 行）。
> `_validate_percent` 由 `0 < percent < 100` 改为 `0 <= percent <= 100`。
> 8/8 测试通过；未改测试、未新增依赖、未改无关文件。

Refresh the browser: the task, tool records, and final answer remain.
`ui_after_refresh.png` is the actual capture.

## 4. Show diff and tests

```bash
cd <repo-root>
cat artifacts/v1-p1c-r1/git_diff.patch
cat artifacts/v1-p1c-r1/tests_before.log
cat artifacts/v1-p1c-r1/tests_after.log
```

Expected:

- only `shopcart/pricing.py` changed;
- before: 6 passed / 2 errors;
- after: 8/8 OK, exit 0;
- test files unchanged.

## 5. Runtime stop and history

The live runtime was stopped with:

```bash
DELETE /api/conversations/6d62b…/runtime   # 204
```

After stop:

- `GET /api/conversations/6d62b…` → 200, `finished`;
- events: 33 (unchanged);
- runtime: `missing`, `can_resume:true`;
- containers: 0;
- Canvas still shows the full task/tool/final history
  (`ui_after_runtime_stop.png`).

Opening the conversation can auto-resume a new container (`can_resume:true`);
that is an official behavior and does **not** call a model. Stop it again with
the same runtime DELETE if desired.

**Never call `DELETE /api/conversations/{id}` for the live demo.** Keep the
Conversation record until after the interview.

## 6. Virtual key

The final key was revoked:

- delete HTTP 200;
- old key `GET /v1/models` → **401** (`token_not_found_in_db`);
- local key files removed;
- token never written to an artifact.

The DeepSeek provider key and LiteLLM master key were never in the
conversation or container. See `security_check.json`, `key_revocation_401.json`.

## 7. Re-run a new live task (new authorization required)

The previous run's authorization does not carry over. For a new paid run:

1. Get explicit authorization and accept the soft-budget risk, or use a
   provider-side hard quota.
2. Create a new 15-minute virtual key, one model, `max_parallel_requests=1`,
   `rpm_limit=2`, `max_budget=1`; update the `evocode-deepseek` profile.
3. Start a new isolated workspace from Canvas (New Chat → Create thread folder →
   New isolated workspace). The Canvas UI does not expose `autotitle`; the
   known workaround is to add the official `autotitle:false` field to the
   browser `POST /api/conversations` request, or accept the title/agent
   `max_parallel_requests` 429 and resume after reset.
4. Send the task; the agent clones
   `http://host.docker.internal:19000/python-bugfix-demo.git` into `/workspace`.
5. `rpm_limit=2` will pause after two calls per minute; wait for the reset and
   send a short UI continuation. The final run used three UI turns.
6. Keep the Conversation; stop only the runtime; capture screenshots; revoke
   the key; test 401.

## 8. Stop and reset

```bash
wsl -d Ubuntu -u root -- bash <repo-root>/scripts/stop_demo.sh
```

Preserves Canvas volume, gateway data, keys, and the live Conversation.

```bash
bash scripts/reset_demo_repo.sh --dry-run
bash scripts/reset_demo_repo.sh             # refuses dirty unless --force
```

Reset only touches the dedicated fixture (or an explicit `.runtime/p1c/` test
target); it never deletes the live Conversation. It does not run `git clean`
unless `--clean` is explicit.

## 9. Security notes

- Execution container: uid `1001:1001`, cap-drop ALL, no-new-privileges,
  1 GiB / 1 CPU / 128 PIDs, no Docker socket.
- No host HOME or other project mount; the agent works in an isolated
  `/workspace` and clones a read-only fixture.
- DeepSeek provider key only in LiteLLM; conversation gets a short-lived
  virtual key; key revoked after.
- Residual: rootful Docker, writable rootfs, open egress, and LiteLLM budget is
  not a strict financial hard cap.

## 10. Evidence map

| File | Meaning |
| - | - |
| `artifacts/v1-p1c-r1/report.md` | final report |
| `agent_trace.json` | 33 live events |
| `final_response.json` / `agent_final_response.json` | final agent answer |
| `git_diff.patch` | one-line agent edit |
| `tests_before.log` / `tests_after.log` | 6/2 → 8/8 |
| `model_usage.json` | 11 calls, 61,067/761 tokens, $0.0042934 |
| `ui_conversation.png` | completed conversation |
| `ui_tool_calls.png` | edit/test tool records |
| `ui_after_refresh.png` | history after refresh |
| `ui_after_runtime_stop.png` | history with runtime missing |
| `conversation_persistence.json` | runtime stop/history verification |
| `ui_create_request.json` | browser `POST /api/conversations` with `autotitle:false` |
| `key_revocation_401.json` | revoked key 401 |
| `security_check.json` | container security |

## Historical note

The old V1-P1B conversation `6cb797e1` was deleted during the earlier cleanup
and cannot be replayed; that is documented in `artifacts/v1-p1c/`. The new live
conversation `6d62b508` is preserved and is the one to demo.
