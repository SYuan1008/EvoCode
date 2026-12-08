# V1-P1A — Official Docker Conversation Runtime Integration

## 1. Official capability

OpenHands **Option 3 — With Multiple Docker Sandboxes** is documented in the
upstream README:

```sh
OH_CONVERSATION_RUNTIME=docker agent-canvas
```

The implementation is present in the OpenHands Agent Server v1.66.0 image:

- `openhands/agent_server/docker_runtime/registry.py` —
  `DockerConversationRegistry`, `_build_container()`
- `openhands/agent_server/docker_runtime/routers.py` —
  `POST /api/conversations` starts a conversation and its container
- `openhands/agent_server/docker_runtime/provisioning.py` —
  per-conversation workspace and encryption identity
- `openhands/agent_server/conversation_registry.py` — selects the Docker
  registry when `Config.conversation_runtime == "docker"`

The outer Agent Server remains the trusted control service. It creates one
`agent-server` container per conversation and proxies conversation requests to
it. The Docker socket is **not** mounted into that conversation container.

## 2. Local implementation

V1-P1A runs the outer Agent Server on the WSL2 host (not in a container) so that
the per-conversation container's `127.0.0.1:<random>` port is reachable, as the
official design expects.

```
WSL2 host
  outer Agent Server  (uid 1001 + docker group 1000, port 8001)
    │  docker CLI / /var/run/docker.sock
    ▼
  agent-server-conversation-<uuid>   (one per conversation)
    image: ghcr.io/openhands/agent-server@sha256:fd7ff9…
    user 1001:1001, cap-drop ALL, no-new-privileges
    mounts: conversation dir, per-conversation persistence,
            /workspace (fixture), worktrees path
    no /var/run/docker.sock
```

The trusted outer process is started with `setpriv` (uid 1001, gid 1001,
supplementary group 1000) so it can use the Docker socket without permanently
adding the user to the `docker` group. The inner container runs as `1001:1001`
with `--cap-drop ALL` and `no-new-privileges`.

## 3. Pinned artifacts

| Item | Value |
| - | - |
| Outer Agent Server | `openhands-agent-server==1.66.0` (PyPI venv) |
| SDK / tools / workspace | `1.66.0` each |
| Runtime image | `ghcr.io/openhands/agent-server@sha256:fd7ff9133b4433cd4b926742c806e6c8328d9751dee4c72bb473cc9eb9157459` |
| Runtime image tag | `latest-python` (digest-pinned; 1.45 GiB compressed) |
| Resource limits | 1 GiB / 1 CPU / 128 PIDs |
| State | `.runtime/p1a-state` |
| Secrets | `.runtime/p1a-oh-secret`, `.runtime/p1a-api-key` (mode 600, not in Git) |

## 4. Commands

```bash
# Start the outer control service (uid 1001 + docker group)
wsl -d Ubuntu -u root -- bash scripts/start_p1a_runtime.sh

# Health/runtime/image/V1-P0 assertions
wsl -d Ubuntu -u root -- bash scripts/check_p1a_runtime.sh

# Create a docker-runtime conversation and run the fixed probe
wsl -d Ubuntu -u root -- python3 scripts/p1a_probe.py

# Security regression test (requires a live conversation id)
wsl -d Ubuntu -u root -- python3 scripts/p1a_credential_test.py --conversation-id <id>

# Stop (keeps state and secrets)
wsl -d Ubuntu -u root -- bash scripts/stop_p1a_runtime.sh
```

`p1a_probe.py` creates a conversation with a **fake sentinel LLM key** and does
not run the model. It prints `probe_exit_code` and writes evidence to
`artifacts/v1-p1a/`.

## 5. Real container identity (observed)

| Field | Value |
| - | - |
| Container | `agent-server-conversation-14bfc633-2a39-4662-af10-50dac33d5015` |
| ID | `114d32b4ad61` |
| Image | `ghcr.io/openhands/agent-server@sha256:fd7ff913…` |
| User | `1001:1001` |
| Privileged | `false` |
| Network | `bridge` (eth0 present) |
| Root filesystem | writable (`ReadonlyRootfs=false`) |
| Capabilities | `CapDrop=["ALL"]`, all `Cap* = 0` |
| No new privileges | `NoNewPrivs: 1` |
| Memory / swap | `1073741824` / `2147483648` |
| CPU / PIDs | `NanoCpus=1000000000` / `PidsLimit=128` |
| Auto-remove | `true` |
| Port | random host port, `127.0.0.1` only |
| Mounts | conversation dir, per-conversation persistence, `/workspace`, worktrees path |
| Docker socket | absent |

Raw: `artifacts/v1-p1a/03_container_inspect.json`,
`04_container_security.json`, `05_container_top.txt`, `07_probe_response.json`.

## 6. Fixed probe result

The probe ran through the same outer proxy path an agent tool uses:
`POST /api/conversations/<id>/bash/execute_bash_command`.

- `uid=1001 gid=1001`, no supplementary docker group.
- All capability sets zero; `NoNewPrivs: 1`.
- `/workspace` is the disposable fixture; write succeeds.
- Root filesystem is **writable at the Docker level**, but writing `/` is denied
  to the unprivileged uid. This is not `--read-only`.
- `/var/run/docker.sock` absent; `/mnt` empty.
- `<user-home>` contains only the host-path worktrees mount target created by
  the official runtime; no other host project or HOME content.
- Outer sentinel file and outer env sentinel are **not visible**.
- PID 1 environment **contains** `OH_SECRET_KEY` and
  `OH_SESSION_API_KEYS_0` (redacted in evidence).
- `base_state.json` is readable by the shell and contains the encrypted model
  key.

Probe exit code: `0`. Evidence: `07_probe_response.json`,
`09_followup_response.json`, `10_paths_response.json`.

## 7. Critical security finding — model key recoverable by the shell

The execution container receives a **per-conversation** `OH_SECRET_KEY` and
session API key (not the outer global ones; `17_key_scope.json` shows
`inner_secret_equals_outer_global=false`). The conversation state file
`/var/openhands/conversations/<id>/base_state.json` stores
`agent.llm.api_key` as Fernet ciphertext. The shell can:

1. read `OH_SECRET_KEY` from `/proc/1/environ`;
2. read `base_state.json` (owned by uid 1001);
3. decrypt the model key with `openssl`.

This was demonstrated with a **fake sentinel key**:
`15_copy_decrypt.json` reports `HMAC_OK=True`, `OPENSSL_RC=0`,
`SENTINEL_MATCH=True`.

**Impact:** with a real model key, an agent shell (or any code it runs) can
recover that key and potentially exfiltrate/abuse it. The outer global secret
and outer session key are not exposed, and other conversations are not directly
reachable, but the per-conversation model credential is.

This is an upstream design property: the agent server and its tools share one
container, and the model key must be available to the agent loop in that
container. It is a **critical credential-isolation gap**, not a container-boundary
bypass.

## 8. What is verified / not verified

| Property | Status |
| - | - |
| Official Docker runtime selected (`conversation_runtime=docker`) | REAL_TESTED |
| Per-conversation container created by outer control service | REAL_TESTED |
| Actual tool path (outer proxy → inner bash) | REAL_TESTED |
| No Docker socket inside execution container | REAL_TESTED |
| Only fixture + per-conversation state mounted | REAL_TESTED |
| No other host project / Windows drive | REAL_TESTED |
| 1 GiB / 1 CPU / 128 PIDs enforced | REAL_TESTED |
| Bridge network, egress open | REAL_TESTED |
| Container removed on runtime delete | REAL_TESTED |
| Repeat create/delete | REAL_TESTED |
| Model key cannot be read by execution shell | **FAILED** (sentinel decrypted) |
| Cross-conversation state isolation | NOT_TESTED (separate mounts suggest isolated) |
| Custom seccomp/AppArmor | NOT_TESTED (Docker default) |
| Root filesystem read-only | NOT_CONFIGURED (official runtime leaves it writable) |
| Network egress allowlist | NOT_CONFIGURED |
| Real model call | NOT_TESTED (0 calls) |

## 9. Verdict

Runtime integration and container isolation: **PASS**.

Credential isolation: **FAIL** — the per-conversation model key is recoverable by
the execution shell. V1-P1B must not use a real provider key until this is
mitigated (e.g., a model gateway with per-run scoped tokens, or an upstream
change that separates the agent loop from the tool container).
