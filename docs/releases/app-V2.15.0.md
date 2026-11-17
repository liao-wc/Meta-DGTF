# App V2.15.0（2026-11-18）· 满血默认：真引擎 + LLM 复核修复 · SA V0.14.0

## 一句话

按用户选择，新架构“满血版”成为默认：深/研究任务默认走移植内核 `kernel_engine`，工具任务走 `agent_loop`，非对话任务启用 LLM 复核 + 有界修复；纯对话仍由 `backend_chain` 直答，答案逐字不变。

## 默认行为

| 场景 | 默认路径 |
|---|---|
| 纯对话 / 问候 / 普通问答 | `backend_chain` 直答；确定性复核，不调用 LLM 改写 |
| 工具 / 写任务 | `agent_loop`（remote 可用、非只读时）；真实工具循环 |
| 深度研究 / 显式 `prefer_backend="engine"` | `kernel_engine`（SA 内移植的 V2.4.1 引擎快照） |
| 显式 `engine` / `prefer_backend` | 按显式值 |
| 团队 | `team_engine` |

## 满血复核

- 非对话任务（`agent_loop` / `kernel_engine` / `dgtf_engine` / 研究/执行路径）默认：
  - LLM 复核器判断答案是否可交付；
  - negative 时最多修复 1 次（`review_repairs=1`）；
  - 修复后仍 negative → `pre.review` fail → 阻断发布。
- 纯对话：确定性复核，不调用 LLM 修复；答案逐字保持。
- 无 key 时复核自动降级为确定性规则，不假成功。
- 关闭满血：`ctx.full_power=false` 或 `DGTF_SA_FULL_POWER=0`；`review_repairs` 可调。

## 代价与边界

- `kernel_engine` 分钟级、可能调用外部 API/计费；这是“满血默认”的明确代价。
- LLM 复核/修复会额外调用一次远程模型；无 key 时只做确定性复核。
- `dgtf_engine` 适配器仍可显式选择；日常不再自动选它，深任务默认 `kernel_engine`。
- 回滚：`DGTF_SA_FULL_POWER=0` 可关复核修复，显式 `engine="backend_chain"` 可强制直答；整版回滚用 git tag/revert。

## 验证

- 纯对话 golden 32/32 逐字 PASS
- SA 单测 241/241（skipped=1）
- fast_gate 36/36
- App 自测 495/0（重启后复验）
- 架构 E2E dry_run PASS（重启后复验）
- 新增 `test_dgtf_arch_full_power.py`：深任务→kernel_engine、纯对话不触发 LLM 复核、任务坏答案→LLM 修复后发布
