# Docker Security Boundary — V1-P0

## 1. What is actually running

| Item | Value |
| - | - |
| Host | Windows 11 26200.9974 + WSL2 2.6.3.0 (kernel 6.6.87.2) |
| Linux distro | Ubuntu 24.04.1 LTS |
| Container runtime | Docker Engine **29.1.3** (Ubuntu `docker.io` package) |
| containerd / runc | 2.2.1 / 1.3.4 |
| Storage / cgroup | overlayfs / cgroup v2 (systemd driver) |
| Docker context | `default`, `unix:///var/run/docker.sock` |
| Rootless? | **No** — rootful dockerd inside WSL2 |
| Docker Desktop? | **No** — Docker Desktop was uninstalled 2026-08-27 and was not reinstalled |

Docker Desktop would add a VM boundary between containers and the WSL
filesystem. Docker Engine in WSL2 does not: containers share the WSL kernel.
This document therefore does **not** claim Docker Desktop-level isolation.

## 2. Hardened probe configuration

The probe image is built locally from Ubuntu's `busybox-static`; no untrusted
image was pulled. Identity: `evocode/probe-busybox:1`,
`sha256:242a4a779065c52a4c9d1645d7f4fa7fddf772dede71139b84d899fc3dc602bc`,
1,150,475 bytes.

```
docker run --init --cpus 1 --memory 1g --memory-swap 1g --pids-limit 64 \
  --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --user 65534:65534 --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  -v .../demo/repositories/python-bugfix-demo:/workspace:rw \
  evocode/probe-busybox:1 -c '<reviewed probe>'
```

Raw evidence: `artifacts/v1-p0/docker/` — `10_inspect.json`,
`10_hostconfig.json`, `11_probe.txt`, `12_timeout.txt`, `13_leftovers.txt`.

## 3. Observed results

| Property | Observed | Status |
| - | - | - |
| Runtime UID/GID | `uid=65534 gid=65534` | PASS (non-root) |
| Root filesystem | `overlay / overlay ro,…`; write → `Read-only file system` | PASS |
| Workspace | only the fixture is visible; write succeeds inside `/workspace` | PASS |
| Capabilities | `CapInh/Prm/Eff/Bnd/Amb = 0` | PASS |
| Privilege escalation | `NoNewPrivs: 1` | PASS |
| Docker socket | `/var/run/docker.sock` absent | PASS |
| Host paths | `/mnt/c`, `<user-home>`, project docs absent | PASS |
| Network | only `lo`; no eth0 | PASS |
| PID limit | `pids.max=64` | PASS |
| Memory limit | `memory.max=1073741824` (1 GiB) | PASS |
| CPU limit | `cpu.max=100000 100000` (**1 CPU quota**) | PASS |
| Timeout | `timeout 5` → exit **124**, elapsed **5 s** | PASS |
| Environment | only `HOME/HOSTNAME/PATH/PWD/SHLVL`; no host proxy or keys | PASS |
| `nproc` | reports **20** (host CPU count) | **Caveat**: `nproc` is not cgroup-aware; the 1-CPU quota is enforced by `cpu.max`, not by `nproc`. |

No `--privileged`, no `--network host`, no `--pid host`, no host device, no
Docker socket, and no host home mount were used.

## 4. Agent Canvas container boundary

The workbench container is **not** the same as the hardened probe. It is the
trusted control service plus the agent runtime in one container:

```
docker run -d --name evocode-agent-canvas \
  --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  -v evocode-openhands-data:/home/openhands/.openhands \
  -v .../demo/repositories:/projects \
  -e AGENT_CANVAS_ALLOW_LAN_SESSION_KEY=true \
  --memory 4g --pids-limit 512 \
  --cap-drop ALL --security-opt no-new-privileges:true \
  ghcr.io/openhands/agent-canvas@sha256:76bc2676…
```

- Loopback-only publish; no LAN or public exposure.
- No Docker socket, no host home, no Windows drive.
- The agent can read and write only `/projects` (the disposable fixture) plus
  its own state volume.
- Outbound network is available because the agent must reach an authorized
  model API. **This is not an offline sandbox.**
- The workspace is made world-writable (`a+rwX`) so the image user (uid 10001)
  can edit it. This is acceptable only because the directory is a disposable
  fixture with no secrets.

`scripts/check_demo.sh` asserts privileged=false, no `docker.sock` mount,
non-host network, loopback port binding, memory limit, and HTTP 200.

## 5. What is NOT proven

- Per-conversation or per-task isolation. V1-P0 runs one long-lived container;
  a task can see the whole mounted fixture for the life of the container.
- Resistance to a determined malicious payload or kernel exploit. The probe
  demonstrates configuration, not exploit resistance.
- Custom seccomp/AppArmor profiles. Docker's default seccomp profile applies.
- User-namespace remapping. The container runs as uid 10001/65534 but the
  daemon is rootful and UID 0 in the container maps to UID 0 on the WSL host.
- Network egress control. The agent container has bridge networking.
- Disk I/O quotas and GPU exposure (GPU is not passed through).
- Docker Desktop VM isolation (not installed).

## 6. Operational rules for this project

1. Only mount `demo/repositories`; never `$HOME`, the project tree, SSH keys,
   `~/.docker`, or a Windows drive.
2. Never add `/var/run/docker.sock` to the agent container.
3. Never use `--privileged`, `--network host`, or `--pid host`.
4. Keep the UI on `127.0.0.1`; do not add a tunnel or reverse proxy.
5. Treat the agent container as **semi-trusted**: acceptable for a reviewed,
   disposable fixture, not for arbitrary untrusted repositories.
6. Do not enable real LLM execution until the user authorizes a model and a
   budget; this round ran with `REAL_LLM_CALLS=0`.

## 7. Observed details of the actual Agent Canvas container

- User: `uid=10001(openhands) gid=10001(openhands)`, also a member of `27(sudo)`.
- `/usr/bin/sudo` exists, but `sudo -n id` fails with:
  `sudo: The "no new privileges" flag is set, which prevents sudo from running as root.`
- `CapInh/Prm/Eff/Bnd/Amb = 0000000000000000`; `NoNewPrivs: 1`.
- `/var/run/docker.sock` absent; `<user-home>` absent; `/mnt` empty.
- Only `lo` and `eth0` (Docker bridge) exist; `/projects` is writable by uid 10001.
- The environment contains only image/Agent Canvas variables; no host proxy
  variables or host credentials. `VITE_POSTHOG_API_KEY` is a public frontend
  analytics key baked into the image, not a user secret.

The image's sudo group membership is **not usable** under the deployed
`--security-opt no-new-privileges:true --cap-drop ALL` flags. Removing either
flag would allow container-root escalation (still bounded by the mount set, but
it would weaken the boundary). Do not remove them for convenience.

Container restart note: WSL2 idle shutdown stops the distro and therefore
Docker. This is a lifecycle artifact, not an application crash. The PowerShell
start script keeps a hidden WSL session alive; see
`docs/local_architecture.md` §7.
