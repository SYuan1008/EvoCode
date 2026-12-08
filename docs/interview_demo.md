# Five-Minute Interview Demo

**Setup:** `bash scripts/start_evocode.sh`, open http://127.0.0.1:8010/.
The console makes no paid call. The official Canvas is available at
http://127.0.0.1:8000/canvas.

## 0:00–0:30 — Frame the product

Say:

> EvoCode is a local coding-agent product built around OpenHands and LiteLLM.
> It has three real workflows — single agent, Coder/Reviewer/Tester, and a real
> SkillOpt self-evolution loop — with saved evidence for every number.

Point to the top chips: Canvas up, Agent Server up, Gateway up, v1 current,
0 paid calls.

## 0:30–1:20 — Overview

Open **Overview**.

- Four metrics: 113 real calls, US$0.05086502 real spend, 14 real runs, current
  skill v1.
- Architecture: official Canvas and Agent Server reused; EvoCode console is a
  thin control plane; SkillStore holds v1 current / v2 rejected.
- Cost bars separate real from Fake Upstream/Mock.
- Experiment status: V3-P2C ends in `REJECT_NO_STRICT_IMPROVEMENT`.

Talking point: this is an integration product, not a reimplementation of
OpenHands.

## 1:20–2:10 — Coding Agent

Open **Coding Agent**.

- Real conversation `6d62b508-…`.
- Show the user task, terminal/file-editor timeline, git diff, 8/8 tests,
  11 calls / 61,828 tokens / US$0.0042934.
- Click **Open Agent Canvas** to show the official UI and history.

Talking point: replay is read-only; the disabled “New run” needs a new paid
authorization and short-lived key.

## 2:10–3:00 — Multi-Agent

Open **Multi-Agent**.

- Three independent role cards: Coder → Reviewer → Tester.
- Reviewer APPROVE and its reasoning; Tester independent 8/8.
- Real V2-P1: 21 calls / US$0.0092683.
- Scroll to the amber **MOCK** card: V2-P0 `REQUEST_CHANGES → rework → APPROVE`
  is Fake Upstream, not the real run.

Talking point: do not compare V1 and V2 scores across different tasks.

## 3:00–4:15 — Self-Evolution

Open **Self-Evolution**.

- Two real Ledger traces: T-A first pass action 12; T-B first pass action 11,
  then a git-diff action; both max iterations.
- One real SkillOpt reflection, raw DeepSeek JSON, two EditRecords.
- Candidate v2 and the v1 → v2 diff.
- Four real Scheduler runs: v1 2/2 and v2 2/2 hard/complete.
- Gate: `REJECT_NO_STRICT_IMPROVEMENT`; v1 current; v2 rejected.
- Click **Inspect optimizer trace** to show raw evidence and sanitized input
  hashes.

Talking point: the mechanism is real end-to-end; the candidate was rejected
honestly. The observed efficiency drop (-23.1% calls, -28.6% tokens, -31.1%
cost) is small-sample and secondary.

## 4:15–4:45 — Evaluation

Open **Evaluation**.

- Filter REAL and MOCK; point out V3-P2B complete=0/2.
- Point out V3-P2C optimizer row and four validation rows.
- Open one evidence drawer.
- State the caveat: no statistical/generalization claim.

## 4:45–5:00 — Close

Say:

> V1/V2 prove real agent workflows. V3 proves the self-evolution mechanism,
> including a real rejection. V4 makes it a runnable product. The next
> research step is finding a task where v1 genuinely underperforms, not
> relaxing the Gate.

Open questions to invite: how to design harder held-out tasks, how to make
cost caps strict, and how to measure completion strategy at scale.

## Do not say

- “The skill improved by 31%.” — cost dropped in a 2-versus-2 tie; that is not
  capability improvement.
- “v2 was adopted.” — it was rejected; v1 is current.
- “Multi-agent is better.” — V1/V2 used different tasks.
- “This is a hard sandbox.” — it is a bounded Docker runtime with documented
  residual risks.
