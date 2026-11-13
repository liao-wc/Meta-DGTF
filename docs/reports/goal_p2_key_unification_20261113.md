# 目标轮 2 · 密钥统一收口与证据刷新

日期：2026-11-13 14:40（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 大模型 API 统一使用 Super Agent KEY / App 生产级闭环
轮次：2

## 本轮改动（提交 0f6d36d、ac416b3；App 2.11.108）

1. 密钥统一收口到 `Super_Agent_API_KEY`：
   - `dgtf_config.yaml` 注释优先级改为 `Super_Agent_API_KEY > DGTF_API_KEY > OPENAI_API_KEY > api.key`，
     设置方法改为环境变量/.env 的 Super_Agent_API_KEY，旧名标注为兼容读取。
   - `dgtf_app/engine_runner.py` 两处兜底分支改为先读 Super_Agent_API_KEY 再回落 DGTF_API_KEY，
     凭据来源同步上报 `Super_Agent_API_KEY`。
   - `dgtf_app/ai_dual_review.py` 文档同步统一键名。
2. 版本与发布：App 2.11.108，发布说明 `docs/releases/app-V2.11.108.md`、CHANGELOG 段落、
   README/NAMING/PROJECT_LAYOUT 同步。
3. 验收证据刷新：强制重跑 `scripts/final_acceptance.py`，acceptance 证据更新为
   `PASS 21 / SKIP 8 / FAIL 2`（2026-11-13T14:18:52），README 与状态快照数字同步。

## 验证

| 项目 | 结果 |
|---|---|
| llm_credentials_check | **ok=true**，policy=super_agent_key_only，key_source=Super_Agent_API_KEY，mismatched=[]，runtime_aliases_set=true |
| py_compile（engine_runner / ai_dual_review） | 通过 |
| acceptance 证据 | 已刷新，21/8/2；失败项为 replay_guard、process_gate_guard（见下） |
| 发布门禁 | 26–28 PASS / 4–6 FAIL 波动（受并行会话并发跑引擎门禁影响） |

## 验收失败项分析

1. `replay_guard`：阈值未达（answered_now >= 80、gaps_cleared >= 15、official_now >= 110）——
   需要真实答题/补缺数据积累，属数据与能力面。
2. `process_gate_guard`：audit unrepaired == 0 未满足、standard_all ratio >= 0.75 未满足——
   需要清理未修复审计项并提升标准覆盖比例。
3. 四层 probe 证据仍为 V2.3.1 且早于当前引擎构件；fidelity_gate 证据约 98h 未刷新。

## 并发约束

并行工作会话同轮在跑 fast_gate/acceptance（同一台机器、同一引擎锁），本轮两次 fast_gate
刷新均因并发卡住被本会话终止，避免长期占用共享引擎锁。发布门禁的 fast_gate 证据需在
无并行验收的窗口单独刷新。

## 剩余（下一轮）

1. 修 `replay_guard` / `process_gate_guard` 两个质量子门（数据积累 + 审计修复 + 标准覆盖）。
2. 按 V2.4.1 跑四层 layer-goals e2e，刷新 probe 证据（含版本对齐）。
3. 重跑 `scripts/fidelity_gate.py --json docs/fidelity_gate_latest.json` 刷新保真证据。
4. 无并发窗口单独刷新 fast_gate 证据，发布门禁冲 PASS 30+。
5. 打标签 app-V2.11.108 / V2.4.1。
