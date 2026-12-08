# Upstream vs EvoCode (V4-P0)

EvoCode is an **integration and product layer**, not a reimplementation of
OpenHands, LiteLLM, or SkillOpt-Sleep. This distinction is deliberate and is
visible in the code and the console.

## At a glance

| Capability | Upstream | EvoCode contribution |
|---|---|---|
| Agent loop, tools, prompts, event model | OpenHands Agent Server/SDK | pinned local deployment, integration, evidence |
| Canvas UI / conversation rendering | OpenHands Agent Canvas | reuse via link; no fork or rewrite |
| Per-conversation Docker runtime | OpenHands Docker runtime | P1A configuration, limits, key discipline, audit |
| OpenAI-compatible gateway, virtual keys, budgets | LiteLLM Proxy | aliases, nginx path filter, per-run key lifecycle |
| Key/spend database | PostgreSQL + LiteLLM schema | project-local cluster and cost accounting |
| Model | DeepSeek `deepseek-flash` | `evocode-deepseek` alias; non-thinking config |
| Reflection / EditRecord / Gate / staging | SkillOpt-Sleep (`1729976...`) | pinned isolated backend, real experiment design |
| Single-agent demo fixture | EvoCode | `demo/fixtures/`; disposable workspaces |
| Multi-agent workflow | EvoCode | Coder → Reviewer → Tester protocol, frozen tests |
| SkillStore | EvoCode | versioned accept/reject/rollback ledger |
| Real experiment evidence | EvoCode | trace, diff, tests, calls, tokens, cost, keys, containers |
| Unified product console | EvoCode | five modules, sanitized read-only APIs |
| One-click lifecycle | EvoCode | `start/stop/check_evocode.sh` + existing demo scripts |

## Reused without rewriting

- OpenHands Canvas, Agent Server 1.66.0 and Docker Conversation Runtime;
- the agent reasoning/tool loop and `terminal`/`file_editor` tools;
- LiteLLM gateway, virtual keys, provider routing, SpendLogs;
- SkillOpt-Sleep reflection prompt, JSON parser, `EditRecord`, `evaluate_gate`,
  staging/adopt.

## EvoCode original work

- `evocode/roles.py`, `evocode/workflow.py` — role adapters, independent
  conversations, review protocol, tester verification.
- `evocode/evaluation/` — frozen fixtures, conditions, Coder runner, task
  hashes, execution evidence.
- `evocode/evolution/` — trace adapters, SkillStore, gate/store regressions.
- V3-P2C experiment: real completion traces, one real reflection, candidate,
  four real validations, automatic rejection.
- Artifact/evidence discipline: every claimed number has a JSON/log source.
- V4 console: thin product layer over the existing stack.

## What is not implemented

- a new coding-agent framework or algorithm;
- a fork/rewrite of the Canvas frontend;
- a custom hardened sandbox;
- multi-tenant auth, cloud deployment, or billing;
- a proven general skill-improvement result.

## Honest attribution

The coding capability belongs to OpenHands + DeepSeek. The gateway and key
boundary belong to LiteLLM. The reflection/gate primitives belong to
SkillOpt-Sleep. EvoCode's contribution is the reproducible local integration,
the multi-role protocol, the frozen evidence pipeline, the SkillStore, the real
self-evolution experiment, and the product console.
