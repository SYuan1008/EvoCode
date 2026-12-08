const S = {data: null, route: "overview", filter: "ALL"};
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = (n) => (n === null || n === undefined || Number.isNaN(Number(n))) ? "—" : Number(n).toLocaleString("en-US");
const money = (n) => (n === null || n === undefined) ? "—" : "$" + Number(n).toFixed(6);
const pct = (n) => (n === null || n === undefined) ? "—" : (Number(n) * 100).toFixed(1) + "%";
const tag = (t) => `<span class="tag ${esc(t || "NOT_EXECUTED")}">${esc(t || "NOT_EXECUTED")}</span>`;
const yes = (v) => (v === null || v === undefined) ? '<span class="dim">—</span>' : (v ? '<span class="ok">● yes</span>' : '<span class="no">● no</span>');
const pre = (v) => `<pre class="code">${esc(v || "—")}</pre>`;

function statusChip(label, http, note) {
  const ok = http === 200;
  return `<span class="chip ${ok ? "ok" : "bad"}"><span class="dot"></span>${esc(label)} · ${ok ? "up" : "down"}</span>`;
}

function renderChrome() {
  const o = S.data.overview;
  $("#chips").innerHTML = [
    statusChip("Canvas", o.services.canvas.http),
    statusChip("Agent Server", o.services.p1a.http),
    statusChip("Gateway", o.services.gateway.http),
    `<span class="chip"><span class="dot" style="background:var(--green)"></span>${esc(o.skill.current.version)} current</span>`,
    `<span class="chip"><span class="dot" style="background:var(--green)"></span>0 paid calls</span>`
  ].join("");
  $("#crumb").textContent = ({overview:"Overview", coding:"Coding Agent", workflows:"Multi-Agent Workflow", evolution:"Self-Evolution", evaluation:"Evaluation"})[S.route] || "Overview";
  $$("#nav button").forEach(b => b.classList.toggle("active", b.dataset.route === S.route));
}

function renderOverview() {
  const o = S.data.overview;
  const c = o.costs;
  const maxCost = Math.max(...c.rows.map(r => r.cost), 0.0001);
  const services = ["canvas", "p1a", "gateway", "docker"].map(k => {
    const s = o.services[k]; const ok = s.http === 200;
    return `<div class="service"><div><div class="name">${esc(s.label)}</div><div class="meta">${esc(s.note || "")}</div></div>
      <div class="${ok ? "ok" : "no"}">${ok ? "● online" : "● unavailable"}</div></div>`;
  }).join("");
  const arch = o.architecture.map(n => `<div class="node">${tag(n.tag)}<b>${esc(n.title)}</b><span>${esc(n.sub)}</span><span style="margin-top:7px;color:var(--muted)">${esc(n.detail)}</span></div>`).join("");
  const rows = c.rows.map(r => `<div class="costline"><span class="muted">${esc(r.name)}</span>
    <div><div class="bar"><i style="width:${Math.max(3, r.cost / maxCost * 100)}%"></i></div></div>
    <span class="num">${money(r.cost)}</span></div>`).join("");
  const history = o.history.map(h => `<div class="service"><div><div class="name">${tag(h.tag)} ${esc(h.name)}</div>
    <div class="meta">${esc(h.task)} · ${esc(h.status)} · ${num(h.calls)} calls</div></div>
    <div class="num">${money(h.cost)}</div></div>`).join("");
  return `
  <div class="hero">
    <div><div class="badges"><span class="badge" style="background:rgba(53,214,195,.12);color:var(--teal)">REAL EVIDENCE</span>
    <span class="badge" style="background:rgba(87,168,255,.1);color:var(--blue)">LOCAL DEMO</span>
    <span class="badge" style="background:rgba(255,190,92,.1);color:var(--amber)">NO PAID CALLS</span></div>
    <h2>One product.<br>Five real agent workflows.</h2>
    <p>EvoCode unifies a real OpenHands coding agent, a three-role multi-agent workflow, and a real SkillOpt self-evolution loop — with every result traceable to an artifact.</p></div>
    <div><button class="btn primary" data-route="evolution">Open Self-Evolution →</button></div>
  </div>
  <div class="grid g4">
    <div class="card stat"><div class="smallcaps">Real API calls</div><div class="k">${num(o.stats.real_calls)}</div><div class="s">across 5 real experiment groups</div></div>
    <div class="card stat"><div class="smallcaps">Real spend</div><div class="k">${money(o.stats.real_cost)}</div><div class="s">from LiteLLM evidence, not estimates</div></div>
    <div class="card stat"><div class="smallcaps">Real task runs</div><div class="k">${num(o.stats.real_runs)}</div><div class="s">V1 · V2 · V3-P1B/P2B/P2C</div></div>
    <div class="card stat"><div class="smallcaps">Current skill</div><div class="k">v1</div><div class="s">candidate v2 rejected, not adopted</div></div>
  </div>
  <div class="hero-line"></div>
  <div class="grid g2">
    <div class="card"><h3>System architecture</h3><div class="arch">${arch}</div>
      <div class="notice green" style="margin-top:14px">OpenHands Canvas and Agent Server are reused. The console is a thin EvoCode-specific control plane.</div></div>
    <div class="card"><h3>Live local status</h3>${services}
      <div class="divider"></div><div class="row"><span class="muted small">Status checks are HTTP-only and never invoke a model.</span><span class="tag REAL">0 calls</span></div></div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Real spend by experiment</h3>${rows}
      <div class="divider"></div><div class="row"><span class="muted small">Fake Upstream / MockBackend</span><span class="num dim">${money(c.fake.cost)} · ${num(c.fake.calls)} calls</span></div>
      <div class="small dim" style="margin-top:5px">${esc(c.fake.note)}</div></div>
    <div class="card"><h3>Experiment completion</h3>${history}
      <div class="divider"></div><div class="row"><span class="muted small">V3-P2C gate</span><span class="no">REJECT_NO_STRICT_IMPROVEMENT</span></div></div>
  </div>
  <div class="grid g3" style="margin-top:14px">
    <div class="card"><h3>What is proven</h3><div class="small muted">Real single-agent fixes, real three-role review/test workflow, real SkillOpt reflection, real candidate generation and real automated rejection.</div></div>
    <div class="card"><h3>What is not proven</h3><div class="small muted">No broad capability gain; V3-P1B tied, V3-P2B completion failed, V3-P2C candidate was rejected. V1/V2 scores are not cross-task comparisons.</div></div>
    <div class="card"><h3>Next step</h3><div class="small muted">V4 delivery. New paid optimization needs explicit authorization; this console only replays saved evidence.</div></div>
  </div>`;
}

function renderCoding() {
  const c = S.data.coding;
  const evHtml = (e) => {
    if (e.type === "user") return `<div class="ev user"><div class="lbl">User task</div><pre>${esc(e.text)}</pre></div>`;
    if (e.type === "tool") return `<div class="ev tool"><div class="lbl">${esc(e.tool)} tool call</div><pre>${esc(e.command)}</pre></div>`;
    return `<div class="ev observation"><div class="lbl">Observation</div><pre>${esc(e.text)}</pre></div>`;
  };
  const timeline = c.trace.slice(0, 4).map(evHtml).join("");
  const moreTimeline = c.trace.slice(4).map(evHtml).join("");
  return `
  <div class="hero"><div><div class="badges">${tag(c.tag)}<span class="badge" style="background:rgba(87,168,255,.1);color:var(--blue)">HISTORY REPLAY · FREE</span></div>
    <h2>${esc(c.label)}</h2><p>${esc(c.task)} — a real DeepSeek agent run initiated from the official Canvas. Replay is read-only and costs $0.</p></div>
    <div><a class="btn primary" href="${esc(c.canvas_url)}" target="_blank" rel="noopener">Open Agent Canvas ↗</a></div></div>
  <div class="grid g4">
    <div class="card stat"><div class="smallcaps">Conversation</div><div class="k mono" style="font-size:13px">${esc(c.conversation_id)}</div><div class="s">${esc(c.status)} · 33 events</div></div>
    <div class="card stat"><div class="smallcaps">Tests</div><div class="k">8/8</div><div class="s">6 passed + 2 errors before</div></div>
    <div class="card stat"><div class="smallcaps">Real calls</div><div class="k">${num(c.usage.calls)}</div><div class="s">${money(c.usage.cost_usd)}</div></div>
    <div class="card stat"><div class="smallcaps">Tokens</div><div class="k">${num(c.usage.total_tokens)}</div><div class="s">${num(c.usage.prompt_tokens)} in / ${num(c.usage.completion_tokens)} out</div></div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Task & execution timeline</h3><div class="timeline">${timeline}</div>
      ${moreTimeline ? `<details><summary class="btn" style="margin:4px 0 12px">Show ${c.trace.length - 4} more events</summary><div class="timeline">${moreTimeline}</div></details>` : ""}
      <div class="divider"></div><div class="row"><span class="muted small">Read-only replay; no new key, no model request.</span><span class="tag NOT_EXECUTED">NEW RUN NOT_EXECUTED</span><button class="btn" disabled title="New paid runs require a separate authorization">New run — authorization required</button></div></div>
    <div class="card"><h3>Evidence</h3>
      <div class="smallcaps">Git diff</div>${pre(c.diff)}
      <div class="hr"></div><div class="smallcaps">Tests after</div>${pre((c.tests_after || "").slice(0, 3000))}
      <div class="hr"></div><div class="smallcaps">Final response</div><div class="small" style="color:var(--muted);white-space:pre-wrap">${esc(c.final_response)}</div>
      <div class="hr"></div><button class="btn" data-ev="v1">Open raw evidence</button></div>
  </div>
  <div class="card" style="margin-top:14px"><h3>Run controls</h3>
    <div class="notice">History replay is always available. A new paid Agent run is intentionally blocked here; it needs a new authorization, a short-lived key, and an explicit start command. Opening this page never calls a model.</div></div>
  <div class="card" style="margin-top:14px"><div class="row"><h3>New task entry</h3><span class="tag NOT_EXECUTED">WEB EXECUTION NOT EXPOSED</span></div>
    <div class="small muted">Task: <b>warehouse-bugfix</b> · disposable workspace · roles: Coder / Reviewer / Tester · paid runs require authorization.</div>
    <div class="grid g3" style="margin-top:12px">
      ${(c.run_plan?.options || []).map(o => `<div class="card" style="background:#0a1722">
        <div class="row"><b>${esc(o.label)}</b><span class="tag ${o.id === "fake" ? "FAKE_UPSTREAM" : "NOT_EXECUTED"}">${o.id === "fake" ? "FAKE_UPSTREAM" : "AUTHORIZATION"}</span></div>
        <div class="small dim" style="margin:8px 0">${esc(o.note)}</div>
        ${o.url ? `<a class="btn" href="${esc(o.url)}" target="_blank" rel="noopener">Open Canvas ↗</a>` : `<pre class="code">${esc(o.command)}</pre><button class="btn" data-copy="${esc(o.command)}">Copy CLI command</button>`}
      </div>`).join("")}
    </div>
    <div class="notice" style="margin-top:12px">No provider key is configured on this page. A paid run needs a new explicit authorization and a short-lived key; the console never runs host shell commands.</div>
    ${c.fake_task ? `<div class="hr"></div><div class="row"><div><b>${tag("FAKE_UPSTREAM")} New-task path result</b><div class="small muted">${esc(c.fake_task.status)} · tests ${esc(c.fake_task.tests_after?.tests)}/8 · conversation ${esc(c.fake_task.conversation_id)} · key post-revoke ${esc(c.fake_task.post_revoke_models_http)}</div></div><span class="ok">0 real calls</span></div>` : ""}
  </div>`;
}

function renderWorkflows() {
  const w = S.data.workflows;
  const roles = w.roles.map(r => `<div class="card role"><div class="who"><b>${esc(r.role)}</b><span class="status">${esc(r.status)}</span></div>
    <div class="small dim mono">${esc(r.conversation_id)}</div>
    <div class="final">${esc(r.final)}</div>
    <div class="smallcaps">Tool calls</div>
    ${(r.tool_calls || []).map(t => `<div class="small muted">${esc(t.tool)} · <span class="mono">${esc(t.command)}</span></div>`).join("")}
    <div class="row"><span class="small dim">${r.duration ?? "—"}s</span><span class="tag REAL">REAL</span></div></div>`).join("");
  const mock = w.rework_case;
  return `
  <div class="hero"><div><div class="badges">${tag(w.tag)}<span class="badge" style="background:rgba(87,168,255,.1);color:var(--blue)">3 ROLE CONVERSATIONS</span></div>
    <h2>${esc(w.label)}</h2><p>${esc(w.task)} — independent Coder, Reviewer and Tester conversations over the OpenHands Docker runtime.</p></div>
    <div><a class="btn" href="http://127.0.0.1:8000/canvas" target="_blank" rel="noopener">Open Canvas ↗</a></div></div>
  <div class="grid g4">
    <div class="card stat"><div class="smallcaps">Final decision</div><div class="k" style="color:var(--green)">${esc(w.review.final_decision || "—")}</div><div class="s">${esc(w.review.rounds?.length || 0)} review round(s)</div></div>
    <div class="card stat"><div class="smallcaps">Tests</div><div class="k">8/8</div><div class="s">Tester verified independently</div></div>
    <div class="card stat"><div class="smallcaps">Real calls</div><div class="k">${num(w.usage.total?.calls)}</div><div class="s">${money(w.usage.total?.cost_usd)}</div></div>
    <div class="card stat"><div class="smallcaps">Wall time</div><div class="k">${num((w.roles.reduce((a, r) => a + (r.duration || 0), 0)).toFixed(2))}s</div><div class="s">three role runs</div></div>
  </div>
  <div class="grid g3" style="margin-top:14px">${roles}</div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Reviewer evidence</h3><div class="kv"><div class="k">Decision</div><div class="v">${esc(w.review.final_decision)}</div>
      <div class="k">Risk</div><div class="v">${esc(w.review.rounds?.[0]?.risk || "—")}</div>
      <div class="k">Workspace modified</div><div class="v">${esc(w.review.rounds?.[0]?.reviewer_modified_workspace)}</div></div>
      <div class="hr"></div><div class="smallcaps">Reviewer reasoning</div><div class="small" style="color:var(--muted)">${esc(w.review.rounds?.[0]?.reasoning_summary || "")}</div>
      <div class="hr"></div><button class="btn" data-ev="v2">Open raw V2 evidence</button></div>
    <div class="card"><h3>Coder diff</h3>${pre(w.diff)}</div>
  </div>
  <div class="card" style="margin-top:14px;border-color:rgba(255,190,92,.35)">
    <div class="row"><h3 style="margin:0">${tag("MOCK")} ${esc(mock.label)}</h3><span class="small dim">Fake Upstream · 0 real calls</span></div>
    <div class="small muted" style="margin-top:8px">${esc(mock.note)}</div>
    <div class="kv" style="margin-top:10px"><div class="k">Review path</div><div class="v">${(mock.rounds || []).map(r => esc(r.decision)).join(" → ") || "REQUEST_CHANGES → APPROVE"}</div>
      <div class="k">Final</div><div class="v">${esc(mock.decision || "APPROVE")}</div></div>
    <div style="margin-top:10px"><button class="btn" data-ev="v2p0">Open mock evidence</button></div>
  </div>`;
}

function renderEvolution() {
  const e = S.data.evolution;
  const runs = (e.traces.runs || []).map(r => `<div class="card tracecard"><div class="row"><b>${esc(r.label)}</b>${tag("REAL")}</div>
    <div class="small dim mono">${esc(r.conversation_id)}</div>
    <div class="metric"><div><b>${r.action_count}</b><span>actions</span></div><div><b>${r.source_edit_count}</b><span>source edits</span></div>
      <div><b>${r.first_test_pass_index}</b><span>first test pass</span></div><div><b>${r.actions_after_first_pass}</b><span>after pass</span></div></div>
    <div class="small muted" style="margin-top:8px">Finish called: ${r.finish_called ? "yes" : "no"} · ${esc(r.termination_reason)}</div>
    <div class="small dim" style="margin-top:4px">T-A passed on the last action; T-B used one action after pass for git diff/status.</div></div>`).join("");
  const val = (e.validation || []).map(r => `<tr><td>${esc(r.run_label)}</td><td>${esc(r.arm)}</td><td>${yes(r.hard_success)}</td><td>${yes(r.complete_success)}</td>
    <td class="num">${num(r.actual_billing?.calls)}</td><td class="num">${money(r.actual_billing?.cost_usd)}</td>
    <td><button class="btn" data-ev="p2c-${esc(r.run_label)}">evidence</button></td></tr>`).join("");
  const gate = e.gate || {};
  const edits = (e.reflection.edits || []).map(x => `<div class="ev tool"><div class="lbl">EditRecord · ${esc(x.op)}</div><pre>${esc(x.content)}</pre><div class="small dim">${esc(x.rationale || "")}</div></div>`).join("");
  const hist = (e.skill.history || []).slice(-6).map(h => `<div class="service"><div><div class="name">v${esc(h.version)} · ${h.accepted ? '<span class="ok">accepted</span>' : '<span class="no">rejected</span>'}</div>
    <div class="meta">${esc(h.rejection_reason || h.source || "accepted history")}</div></div><span class="tag ${h.accepted ? "REAL" : "MOCK"}">${h.accepted ? "CURRENT/HISTORY" : "REJECTED"}</span></div>`).join("");
  return `
  <div class="hero"><div><div class="badges">${tag("REAL")}<span class="badge" style="background:rgba(180,140,255,.12);color:var(--purple)">SKILLOPT-SLEEP</span><span class="badge" style="background:rgba(255,107,122,.1);color:var(--red)">CANDIDATE REJECTED</span></div>
    <h2>Real self-evolution.<br>Including the rejection.</h2>
    <p>Two real completion-failure traces drove one official SkillOpt reflection, one model-generated Candidate v2, four real Scheduler validations, and an automatic Gate rejection.</p></div>
    <div><button class="btn primary" data-ev="v3p2c-opt">Inspect optimizer trace ←</button></div></div>
  <div class="card"><h3>Actual chain</h3><div class="pipeline">
    <div class="step"><b>1 · Traces</b>Ledger T-A / T-B<br>real</div><div class="arrow">→</div>
    <div class="step"><b>2 · Reflection</b>1 call<br>real</div><div class="arrow">→</div>
    <div class="step"><b>3 · Candidate</b>2 edits<br>real</div><div class="arrow">→</div>
    <div class="step"><b>4 · Validation</b>4 runs<br>real</div><div class="arrow">→</div>
    <div class="step"><b>5 · Gate</b>reject<br>automatic</div></div></div>
  <div class="grid g2" style="margin-top:14px">${runs}</div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>DeepSeek raw reflection</h3><div class="small dim">One real Optimizer call · 864 prompt + 193 completion · ${money(e.reflection.billing?.cost_usd)}</div><div class="hr"></div>${pre(e.reflection.raw)}</div>
    <div class="card"><h3>Model-generated EditRecords</h3><div class="timeline">${edits}</div></div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Candidate v2</h3>${pre(e.reflection.candidate)}</div>
    <div class="card"><h3>Skill v1 → v2 diff</h3>${pre(e.reflection.diff)}</div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Scheduler validation · 4 real runs</h3><table><thead><tr><th>Run</th><th>Arm</th><th>Hard</th><th>Complete</th><th>Calls</th><th>Cost</th><th></th></tr></thead><tbody>${val}</tbody></table>
      <div class="small dim" style="margin-top:8px">v1 and v2 both 2/2 hard and 2/2 complete. The candidate targeted completion, but the task did not expose a completion gap.</div></div>
    <div class="card gate"><h3>Automatic Gate</h3><div class="decision">${esc(gate.decision || "—")}</div>
      <div class="small muted" style="margin-top:8px">Hard: v1 ${gate.hard_success?.v1}/2 vs v2 ${gate.hard_success?.v2}/2 · Complete: v1 ${gate.complete_success?.v1}/2 vs v2 ${gate.complete_success?.v2}/2</div>
      <div class="notice red" style="margin-top:12px">No strict improvement. Candidate rejected; v1 remains current. Not a capability gain.</div>
      <div class="hr"></div><div class="kv"><div class="k">Current skill</div><div class="v">v${esc(e.skill.current.version)} · ${esc(e.skill.hash)}</div><div class="k">Rejected v2</div><div class="v">stored in SkillStore, not adopted</div></div></div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>SkillStore history</h3>${hist}<div class="hr"></div><div class="small dim">Current pointer is v1. The rejected candidate remains available for audit; no rollback was needed.</div></div>
    <div class="card" style="border-color:rgba(255,190,92,.4)"><div class="row"><h3 style="margin:0">${tag("MOCK")} Historical mock accept/rollback</h3><span class="small dim">V3-P0 · 0 real calls</span></div>
      <div class="kv" style="margin-top:10px"><div class="k">Gate action</div><div class="v">${esc(e.mock.gate_action)}</div><div class="k">Scores</div><div class="v">${esc(e.mock.baseline_score)} → ${esc(e.mock.candidate_score)}</div>
        <div class="k">Accepted version</div><div class="v">v${esc(e.mock.accepted_version)}</div><div class="k">Rollback</div><div class="v">${e.mock.rollback_ok ? "restored" : "—"}</div></div>
      <div class="notice" style="margin-top:10px">${esc(e.mock.note)}</div></div>
  </div>
  <div class="card" style="margin-top:14px"><div class="row"><h3>Parser / Billing held-out</h3><span class="tag NOT_EXECUTED">NOT_EXECUTED</span></div>
    <div class="small muted" style="margin-top:8px">Not run because Candidate v2 was rejected at validation. The held-out tests remain unused and unmodified.</div></div>`;
}

function renderEvaluation() {
  const ev = S.data.evaluation;
  const rows = ev.rows.filter(r => S.filter === "ALL" || r.tag === S.filter);
  const body = rows.map(r => `<tr><td>${tag(r.tag)}</td><td><b>${esc(r.experiment)}</b></td><td>${esc(r.task)}</td><td>${esc(r.condition)}</td>
    <td>${yes(r.hard)}</td><td>${yes(r.complete)}</td><td class="num">${num(r.calls)}</td><td class="num">${num(r.prompt)}</td><td class="num">${num(r.completion)}</td>
    <td class="num">${money(r.cost)}</td><td class="num">${r.wall == null ? "—" : num(r.wall) + "s"}</td><td>${esc(r.skill)}</td>
    <td><button class="btn" data-ev="${esc(r.evidence)}">evidence</button></td></tr>`).join("");
  return `
  <div class="hero"><div><div class="badges">${tag("REAL")}<span class="badge" style="background:rgba(87,168,255,.1);color:var(--blue)">ORIGINAL JSON SOURCE</span></div>
    <h2>Evaluation, without inflated claims.</h2><p>Every row is backed by saved evidence. Real and Mock rows are separated; no cross-task score comparison is made.</p></div></div>
  <div class="card"><div class="toolbar"><span class="smallcaps">Filter</span>${["ALL","REAL","MOCK"].map(f => `<button class="pill ${S.filter===f?"active":""}" data-filter="${f}">${f}</button>`).join("")}<span class="spacer"></span>
    <span class="small dim">${rows.length} row(s) shown · ${ev.rows.length} total</span></div>
    <div style="overflow:auto"><table><thead><tr><th>Type</th><th>Experiment</th><th>Task</th><th>Condition</th><th>Hard</th><th>Complete</th><th>Calls</th><th>Prompt</th><th>Completion</th><th>Cost</th><th>Wall</th><th>Skill</th><th></th></tr></thead>
    <tbody>${body}</tbody></table></div></div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Reading the evidence</h3>${ev.notes.map(n => `<div class="service"><div class="small" style="color:var(--muted)">${esc(n)}</div></div>`).join("")}</div>
    <div class="card"><h3>Conservative interpretation</h3><div class="notice">V3-P2C observed lower calls/tokens/cost for v2, but both arms were 2/2 and 2/2; the Gate correctly rejected. Efficiency is a secondary observation, not a proven generalization.</div>
      <div class="hr"></div><div class="small dim">Real total: ${num(ev.rows.filter(r=>r.tag==="REAL").reduce((a,r)=>a+(r.calls||0),0))} calls · ${money(ev.rows.filter(r=>r.tag==="REAL").reduce((a,r)=>a+(r.cost||0),0))}</div></div>
  </div>`;
}

function render() {
  if (!S.data) return;
  renderChrome();
  const app = $("#app");
  const map = {overview: renderOverview, coding: renderCoding, workflows: renderWorkflows, evolution: renderEvolution, evaluation: renderEvaluation};
  app.innerHTML = (map[S.route] || renderOverview)();
  $$("[data-route]").forEach(el => el.addEventListener("click", () => go(el.dataset.route)));
  $$("[data-ev]").forEach(el => el.addEventListener("click", () => openEvidence(el.dataset.ev)));
  $$("[data-filter]").forEach(el => el.addEventListener("click", () => { S.filter = el.dataset.filter; render(); }));
  $$("[data-copy]").forEach(el => el.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(el.dataset.copy); el.textContent = "Copied"; }
    catch { el.textContent = "Copy unavailable"; }
  }));
}

function go(route) {
  S.route = route;
  if (location.hash !== "#/" + route) history.replaceState(null, "", "#/" + route);
  render();
  window.scrollTo({top:0, behavior:"smooth"});
}

function routeFromLocation() {
  const h = location.hash.replace(/^#\/?/, "");
  if (["overview","coding","workflows","evolution","evaluation"].includes(h)) return h;
  const p = location.pathname.replace(/^\/+|\/+$/g, "");
  return ["overview","coding","workflows","evolution","evaluation"].includes(p) ? p : "overview";
}

async function openEvidence(id) {
  const d = $("#drawer"), body = $("#drawerBody");
  body.innerHTML = `<div class="empty">Loading evidence…</div>`;
  d.classList.add("open"); d.setAttribute("aria-hidden","false");
  try {
    const r = await fetch("/api/evidence/" + encodeURIComponent(id));
    const ev = await r.json();
    let html = `<h2>${esc(ev.title || id)}</h2><div style="margin:8px 0 14px">${ev.tag ? tag(ev.tag) : ""}</div>`;
    if (ev.diff) html += `<div class="smallcaps">Git diff</div>${pre(ev.diff)}`;
    if (ev.tests) html += `<div class="hr"></div><div class="smallcaps">Tests / output</div>${pre(typeof ev.tests === "string" ? ev.tests : JSON.stringify(ev.tests, null, 2))}`;
    if (ev.final) html += `<div class="hr"></div><div class="smallcaps">Final response</div>${pre(ev.final)}`;
    if (ev.review) html += `<div class="hr"></div><div class="smallcaps">Review</div>${pre(JSON.stringify(ev.review, null, 2))}`;
    if (ev.test) html += `<div class="hr"></div><div class="smallcaps">Test report</div>${pre(JSON.stringify(ev.test, null, 2))}`;
    if (ev.result) html += `<div class="hr"></div><div class="smallcaps">Result</div>${pre(JSON.stringify(ev.result, null, 2).slice(0, 12000))}`;
    if (ev.optimizer) html += `<div class="hr"></div><div class="smallcaps">Optimizer</div>${pre(JSON.stringify(ev.optimizer, null, 2).slice(0, 16000))}`;
    if (ev.candidate) html += `<div class="hr"></div><div class="smallcaps">Candidate</div>${pre(ev.candidate)}`;
    if (ev.gate) html += `<div class="hr"></div><div class="smallcaps">Gate</div>${pre(JSON.stringify(ev.gate, null, 2))}`;
    if (ev.note) html += `<div class="notice" style="margin-top:12px">${esc(ev.note)}</div>`;
    if (ev.error) html += `<div class="notice red">${esc(ev.error)}</div>`;
    body.innerHTML = html;
  } catch (e) {
    body.innerHTML = `<div class="notice red">Evidence unavailable: ${esc(e.message)}</div>`;
  }
}

$("#closeDrawer").addEventListener("click", () => { $("#drawer").classList.remove("open"); $("#drawer").setAttribute("aria-hidden","true"); });
$("#drawer").addEventListener("click", e => { if (e.target.id === "drawer") $("#closeDrawer").click(); });
window.addEventListener("hashchange", () => { S.route = routeFromLocation(); render(); });

(async () => {
  try {
    const r = await fetch("/api/all");
    S.data = await r.json();
    S.route = routeFromLocation();
    const params = new URLSearchParams(location.search);
    if (["ALL","REAL","MOCK"].includes(params.get("filter"))) S.filter = params.get("filter");
    render();
    if (params.get("ev")) setTimeout(() => openEvidence(params.get("ev")), 50);
  } catch (e) {
    $("#app").innerHTML = `<div class="notice red">Console data failed to load: ${esc(e.message)}</div>`;
  }
})();
