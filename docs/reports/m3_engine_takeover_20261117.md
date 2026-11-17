# M3 四层引擎与真实审计接管报告（2026-11-17）

- App：2.14.0
- Super Agent：V0.13.0
- 引擎：V2.4.1（未改）
- 基线：M2 提交 `5c157d32`

## 1. 接管内容

### 1.1 检索进 L5

- `dgtf_arch/retrieval.py` 的层内检索与 workspace evidence 接入 `pipeline._run_impl`。
- 只在 `agent_loop` / `need=research|execute` 路径注入；纯对话不注入。
- 证据只读进入 `AgentLoopEngine` 的 memory，并写入 `arch.retrieval`（source/query/items_n/workspace_chars/claims）。
- 不改变主答案；hybrid 输出仍不改写纯对话。

### 1.2 复核进 L6/L7

- `review.py` 接入 L6 输出调度之后、pre_output 审计之前。
- 确定性 negative：空答案、过程性文本、占位答案、agent_loop 未完成。
- `out_res.review` 与 `arch.review` 留痕；negative 触发 `pre.review` fail。
- 当前默认 `review_repairs=0`（不自动改写答案）；修复入口保留，后续可按 ctx 开启。

### 1.3 四层/审计硬门

- `audit.runtime` 对 `agent_loop` 增加：
  - `runtime.four_layer`：必须有 lane；
  - `runtime.four_layer_coverage`：lane 必须覆盖计划 route。
- `audit.pre_output` 增加 `pre.review`：negative 直接 fail。
- `pre.evidence` 从“仅写意图”扩展到 research/execute 无证据 warn。
- fail → `publication.published=false`，staging 保留 BLOCKED.json；`stop_reason=audit_blocked`。

### 1.4 Oracle 接管

- 工具/写任务且 remote 可用、permission != read-only 时，优先 `agent_loop`；
- 纯对话仍走 `backend_chain` 直答；
- 深任务 `dgtf_engine` / 显式 `kernel_engine` 保持；
- 团队走 `team_engine`（M1 已就绪）。

## 2. 验证

| 项 | 结果 |
|---|---|
| 纯对话 golden | **32 / 32 PASS（逐字）** |
| M3 接管门 | **8 checks PASS**：坏答案阻断、纯对话逐字、11 层 |
| SA 单测 | **238 / 238 PASS（skipped=1）** |
| fast_gate | **36 / 36 PASS** |
| App 自测 | **495 / 0 PASS** |
| 架构 E2E | **PASS**：run `sa-f738f99c16` |

阻断用例：fake backend 返回“我先读取文件，然后执行” → review negative → audit fail → 不发布；正常聊天 → audit pass → 发布且 final 逐字不变。

## 3. 边界

- 复核默认不自动修复，避免引入额外 LLM 调用/改写纯对话。
- 检索只在 agent_loop/research/execute 注入；不保证联网证据真实，外部验证仍 unverified。
- `agent_loop` 仍需要 remote 密钥且非 read-only；没有密钥时走 backend_chain。
- `kernel_engine` 仍显式 opt-in。
