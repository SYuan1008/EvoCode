# EvoCode V1-P0 — Local Architecture

## 1. Deployment shape

```
Windows 11 browser
  │  http://127.0.0.1:8000/canvas   (loopback only)
  ▼
WSL2 Ubuntu 24.04 (systemd, 20 vCPU, 8.18 GiB RAM)
  │
  ├── Docker Engine 29.1.3  (rootful, /var/run/docker.sock)
  │     └── container: evocode-agent-canvas
  │           image: ghcr.io/openhands/agent-canvas@sha256:76bc2676… (v1.48.0)
  │           user:  openhands (uid 10001)
  │           port:  container 8000  →  host 127.0.0.1:8000
  │           state: named volume evocode-openhands-data → /home/openhands/.openhands
  │           code:  host demo/repositories → /projects
  │
  └── project tree: <repo-root> (ext4, not /mnt/c)
```

The Agent Canvas image is an all-in-one distribution: Canvas frontend, Agent
Server (software-agent-sdk v1.66.0), and the automation service. The agent loop
and tools execute **inside this container**, with the mounted `/projects`
directory as the only host code path.

## 2. Path ownership

| Path | Purpose | Mounted into agent? |
| - | - | - |
| `<repo-root>` | project source, docs, scripts | no |
| `…/demo/repositories` | disposable fixtures | **yes**, at `/projects`, read-write |
| `…/demo/results` | reference patch, baseline commit | no |
| `…/demo/logs` | pytest evidence | no |
| `…/artifacts/v1-p0` | environment, docker, UI, test evidence | no |
| `…/.runtime` | scratch space | no |
| Docker volume `evocode-openhands-data` | OpenHands settings, conversations, API key | container-internal only |

The reference fix patch is deliberately outside the mounted directory so the
agent cannot read the answer.

## 3. Trust boundaries

- **Browser → ingress**: loopback only (`-p 127.0.0.1:8000:8000`). No LAN or
  public port is published.
- **Agent → host filesystem**: only `demo/repositories` is bind-mounted. The
  project tree, home directory, SSH keys and Windows drives are not mounted.
- **Agent → Docker**: the container does **not** receive `/var/run/docker.sock`;
  it cannot create, inspect, or control sibling containers.
- **Agent → network**: the container uses the default bridge network so it can
  reach an authorized model API. This is not an offline sandbox. Outbound
  egress is not restricted in V1-P0.
- **Docker daemon**: rootful and reachable only from inside WSL2. The Linux user
  `asadman` is not in the `docker` group; operational scripts run through
  `wsl -d Ubuntu -u root`.

## 4. Why Docker Engine in WSL2 rather than Docker Desktop

Docker Desktop was uninstalled from this machine on 2026-08-27 and the Windows
shell is not elevated, so a per-machine Docker Desktop install would require an
interactive UAC prompt. With explicit user authorization, Docker Engine 29.1.3
was installed from the Ubuntu 24.04 archive **inside WSL2 only**. This is a
rootful Linux daemon, not rootless Docker and not Docker Desktop. The different
security boundary is documented in `docker_security.md`.

## 5. Resource envelope

| Resource | Host / WSL | Container |
| - | - | - |
| CPU | 20 vCPU | 4 GiB memory, 512 pids (no hard CPU cap) |
| RAM | 8.18 GiB total, ~7 GiB available | 4 GiB |
| Disk | 251 GB, 111 GB free | image ~1.6 GiB compressed |
| GPU | RTX 3060 Laptop (not used) | not exposed |

Only one agent stack is intended to run at a time. No local LLM is downloaded
and no GPU memory is reserved for inference.

## 6. Network caveats found on this host

- A WSL proxy environment variable points at `http://127.0.0.1:7890`. That proxy
  returns HTTP 502 for Ubuntu archive requests; apt and pip/uv operations must
  bypass it (`env -u http_proxy -u https_proxy …`).
- `ghcr.io` is reachable directly; Docker Hub (`registry-1.docker.io`) is not
  reliably reachable from this host. The stack is therefore pinned to a GHCR
  image, and the probe image is built locally from Ubuntu's `busybox-static`
  instead of pulling `hello-world`/`alpine`.

## 7. WSL idle lifecycle (important operational detail)

WSL2 shuts an idle distro down after roughly 60 seconds without an attached
session. Because `dockerd` runs inside the distro, `docker.service` and the
Agent Canvas container stop with it. The container is not crash-looping; the
observed `StartedAt` changes were WSL idle shutdowns followed by Docker's
`unless-stopped` restart on the next boot.

`scripts/start_demo.ps1` therefore starts a hidden
`wsl.exe -d Ubuntu -u root -- sleep infinity` keepalive and records its PID in
`.runtime/wsl-keepalive.pid`. `scripts/stop_demo.ps1` terminates it. Running
`start_demo.sh` directly is fine only while an interactive WSL session remains
open; use the PowerShell wrapper for a browser demo.
