# Upstream Reuse and Provenance

This file separates **upstream capabilities** from **work added in V1-P0**. The
project does not claim authorship of OpenHands or Docker functionality.

## 1. Directly reused (no fork, no reimplementation)

| Capability | Upstream | Version / identity | License |
| - | - | - | - |
| Agent Canvas web UI | [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) | v1.48.0, image digest `sha256:76bc2676…` | MIT |
| Agent Server / conversation runtime | [OpenHands/software-agent-sdk](https://github.com/OpenHands/software-agent-sdk) | v1.66.0 (bundled in image) | MIT |
| Agent loop, LLM client, terminal tool, file editor | software-agent-sdk | same image | MIT |
| Automation server | OpenHands image bundle | same image | MIT |
| Container runtime and isolation | Docker Engine / containerd / runc | 29.1.3 / 2.2.1 / 1.3.4 | Apache-2.0 |
| Ingress / session-key handling | Agent Canvas launcher | same image | MIT |

No OpenHands source file was modified. The deployment uses the official image
and official environment variables from the OpenHands Agent Canvas setup docs.

## 2. Added in this round (EvoCode-owned)

| Item | Purpose |
| - | - |
| `config/demo.env` | single source of truth for the pinned image digest and runtime settings |
| `scripts/start_demo.sh` / `.ps1` | reproducible start, loopback-only publish, artifact capture |
| `scripts/stop_demo.sh` / `.ps1` | stop/remove container, keep or purge state volume |
| `scripts/check_demo.sh` / `.ps1` | health and security configuration assertions |
| `scripts/reset_demo_repo.sh` / `.ps1` | restore the fixture to its buggy baseline |
| `scripts/collect_environment.sh` | environment evidence snapshot |
| `demo/repositories/python-bugfix-demo` | hand-written disposable fixture with a real failing test |
| `demo/results/reference_fix.patch` | reference fix kept outside the agent mount |
| `artifacts/v1-p0/docker/*` | probe image and raw isolation evidence |
| `docs/*` | architecture, provenance, security boundary, demo runbook |

## 3. Historical EvoCode code (not reused at runtime)

Stage 1A (TaskSpec, RunRecord, TraceEvent, BudgetGuard, SafetyGate,
WorkspaceGuard, AgentRunExporter) and Stage 1B-1 (SandboxPolicy,
SandboxRuntime, DockerRootlessBackend, SandboxSession, attestation) lived on a
remote server at `/root/data/agent-dev/projects/evocode`. No local copy was
found in the checked paths during this round, so the migration is **DEFERRED**.
Those modules are not imported by the V1-P0 runtime and are not claimed as
integrated. See `artifacts/v1-p0/report/` for the migration evidence.

## 4. Not implemented in this round

- Planner / Coder / Reviewer / Tester multi-agent orchestration
- Agent memory and skill reuse
- Skill self-evolution
- Cost/token accounting beyond what the upstream UI reports
- Per-conversation sandbox creation (the current image runs the agent inside one
  long-lived container)
- Automatic Git diff / trace export into EvoCode artifacts

## 5. What this means for the interview demo

The demonstrable value of V1-P0 is the **integration and safety boundary**: a
pinned upstream agent stack, a real disposable bug-fix fixture, loopback-only UI,
no Docker socket in the agent container, and reproducible start/stop/check
scripts with raw evidence. The agent loop itself is upstream OpenHands, not
EvoCode-authored.
