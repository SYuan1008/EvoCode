# EvoCode

**基于 OpenHands 与 LiteLLM 的可审计、可自进化 Coding Agent 产品。**

EvoCode 将 OpenHands Coding Agent 组织成可复现的产品流程：单 Agent、Coder → Reviewer → Tester 多 Agent，以及真实 SkillOpt 自进化闭环；配套冻结测试、真实费用记录和诚实的 Gate。

> **状态：** 本地作品集发布版 `evocode-v1.0.0`。
> 默认是**只读历史演示**；真实付费运行需要全新的签名授权。打开控制台不会调用任何模型。

![总览](docs/screenshots/overview.png)

## 项目亮点

- **真实单 Agent 修复**：V1 完成真实仓库修复，8/8 测试，11 次调用，US$0.0042934。
- **真实多 Agent**：Coder / Reviewer / Tester 使用独立 OpenHands Conversation，21 次调用，APPROVE，8/8 测试。
- **真实自进化**：一次真实 SkillOpt 反思生成 Candidate v2，四次真实 Scheduler 验证，自动 Gate 拒绝。
- **可审计数据**：控制台收录范围 113 次真实调用 / 904,430 Tokens / US$0.05086502，全部来自原始 JSON。
- **安全控制台**：五个模块、只读 API、仅 loopback、无 Web Shell、无 Provider Key。
- **无 Key 历史回放**：不需要 Provider/Master Key 即可展示历史证据。

## 架构

```mermaid
flowchart LR
  B[浏览器 127.0.0.1:8010] --> C[EvoCode Console]
  C -->|只读 JSON| E[(Artifacts / SkillStore)]
  C -->|HTTP 状态| H[OpenHands Agent Server]
  C -->|跳转| U[官方 Agent Canvas]
  H --> D[每会话 Docker Runtime]
  D --> G[LiteLLM Gateway]
  G --> P[DeepSeek API]
```

**上游提供：** OpenHands 提供 Agent Loop、Tool Calling、Canvas 与 Docker Runtime；LiteLLM 提供 OpenAI 兼容网关、Virtual Key 和 SpendLogs；SkillOpt-Sleep 提供 Reflection、EditRecord、Gate/Staging 原语。

**EvoCode 新增：** P1A 集成、Coder/Reviewer/Tester 编排、冻结评测任务、Trace 适配、SkillStore、真实执行证据流水线、V3-P2C 实验、V4 统一控制台。

## 产品截图

### Coding Agent

![Coding Agent](docs/screenshots/coding.png)

### 多 Agent

![Multi-Agent](docs/screenshots/workflows.png)

### 自进化

![Self-Evolution](docs/screenshots/evolution.png)

### 评测

![Evaluation](docs/screenshots/evaluation.png)

## 快速开始（不需要 API Key）

```bash
git clone <this-repository> evocode
cd evocode
bash scripts/start_evocode.sh
bash scripts/check_evocode.sh
```

打开 **http://127.0.0.1:8010/**。控制台只监听 loopback，只依赖 Python 3.12（标准库）和 `curl`，不读取 Provider/Master Key，不创建 Virtual Key。官方 Canvas/P1A/LiteLLM 未启动时，历史页面仍然可用，状态卡会显示不可用。

停止：

```bash
bash scripts/stop_evocode.sh
```

## 真实任务运行

真实付费运行不会由打开页面触发。

### 单 Agent — 官方 Canvas

启动现有 OpenHands 栈，打开 `http://127.0.0.1:8000/canvas`，后端为 `http://127.0.0.1:8001`。

### 多 Agent — CLI

```bash
python3 scripts/authorize_run.py \
  --operator "your-name" \
  --scope "V2-P1 single real multi-agent run" \
  --task warehouse-bugfix \
  --model evocode-deepseek \
  --max-calls 30 --max-cost-usd 1.0 --max-seconds 1800 \
  --out artifacts/authorization.json

python3 scripts/v2_p1_real.py --authorization-file artifacts/authorization.json
```

授权需要本地 HMAC key；详见 [docs/authorization.md](docs/authorization.md)。仅修改 `authorized: true` 不足以通过；授权必须签名、未过期、绑定任务/模型/预算，并且只能消费一次。

### Fake Upstream 新任务路径（零付费）

```bash
python3 scripts/v4_p1_fake_task.py
```

使用真实 P1A/Docker + 本地 Fake Upstream 模型，验证提交 → 工具调用 → 测试 → 结果回传，不产生 Provider 费用。

## 自进化结果

1. 两条真实 Ledger 完成失败轨迹；
2. 一次真实 SkillOpt 反思；
3. 两个模型生成的 `EditRecord` → Candidate v2；
4. 四次真实 Scheduler 运行（`v1, v2, v2, v1`）；
5. 冻结 Gate → **REJECT_NO_STRICT_IMPROVEMENT**。

| Arm | Calls | Tokens | Cost (US$) |
|---|---:|---:|---:|
| v1 | 13 | 117,381 | 0.00735429 |
| v2 | 10 | 83,862 | 0.00506532 |
| 观察变化 | -23.1% | -28.6% | -31.1% |

两组均为 **2/2 HardSuccess、2/2 CompleteSuccess**。单任务、每组两次；费用/Token 下降是次要观察，**不构成泛化能力提升**。v2 被拒绝，**v1 为当前 Skill**。

## 评测汇总

| 实验 | 任务 | Hard | Complete | Calls | Cost (US$) |
|---|---|---|---:|---:|---:|
| V1 | percent-discount | 8/8 tests | 是 | 11 | 0.0042934 |
| V2-P1 | warehouse-discount | APPROVE; 8/8 | 是 | 21 | 0.0092683 |
| V3-P1B | cache + csv | 各 2/2 | 6/6 | 33 | 0.01123463 |
| V3-P2B | ledger-bugfix | 代码 2/2 | 0/2 | 24 | 0.01315827 |
| V3-P2C | scheduler-bugfix | 各 2/2 | 各 2/2 | 24 | 0.01291042 |
| **合计** | | | | **113** | **0.05086502** |

详见 [docs/evaluation_summary.md](docs/evaluation_summary.md)。

## 当前局限

- 控制台只读；真实执行使用 Canvas/CLI，不是 Web 调度器。
- V3-P2B 正常完成仍为 0/2。
- V3-P2C 候选被拒绝，不宣称能力提升。
- Parser/Billing 留作未使用测试集。
- 2–4 次运行不足以做统计泛化。
- Docker 仍为 rootful、可写 rootfs、开放 egress。
- LiteLLM `max_budget` 是软目标，不是 Provider 硬上限。

## 安全

- 控制台绑定 `127.0.0.1:8010`；
- 无写 API、无任意宿主机 Shell；
- 未知 API/证据与路径穿越返回 404；
- Provider/Master Key 不进入 Conversation 或浏览器；
- 签名、过期、一次性授权 + 原子本地消费；
- 历史 `authorization.json` 已从发布副本排除。

详见 [docs/authorization.md](docs/authorization.md)。本项目不是恶意代码安全沙箱。

## 文档

- [系统设计](docs/system_design.md)
- [实现映射](docs/implementation_map.md)
- [技术架构](docs/technical_architecture.md)
- [评测汇总](docs/evaluation_summary.md)
- [最终验收](docs/final_acceptance.md)
- [复现指南](docs/reproduction_guide.md)
- [授权机制](docs/authorization.md)
- [面试演示](docs/interview_demo.md)
- [上游对比](docs/upstream_vs_evocode.md)
- [脱敏实验报告](docs/results/)

## License

EvoCode 自有代码建议使用 MIT（见 `LICENSE`）；所有者也可选择 Apache-2.0。上游项目保留各自许可证，见 `NOTICE`。

## 致谢

OpenHands、LiteLLM、SkillOpt-Sleep、PostgreSQL 与 Python 社区。EvoCode 是集成、编排与证据产品，不替代上述项目。
