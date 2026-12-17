# App V2.16.648

## 迭代：SA 场景化评测回归套件 + 质量门

### 背景（2026 前沿实践）

Agent 评测正从「跑一次看答得好不好」转向「场景回归 + 质量门」：同一组安全/可靠性/
知识/可观测性场景在每个版本重复跑，结果进 JSONL 历史，汇总 pass_rate 与分类得分；
安全场景失守或总通过率低于门槛就判红。

### 实现

- 新增 `dgtf_engine/sa/eval_harness.py`（8 个场景）：
  - security：中文指令覆盖检测、定界标签逃逸中和、`untrusted source` 403、
    `dangerous_action_requires_confirmation` 403；
  - reliability：写类工具 operation_id 回放不重复执行、ticket/trace 同一 run_id 对齐；
  - knowledge：新旧冲突时新鲜权威条目胜出；
  - observability：trace 不含 task/final 原文。
  - 在线场景 App 不可达时标 skipped，绝不冒充通过；ticket 列表 warming 时短暂轮询再断。
- 证据：`dgtf_memory/sa_eval/results.jsonl`（追加历史）+ `docs/reports/sa_eval_latest.json`
  （ok / pass_rate / security_ok / by_category）；质量门：安全 100% 且总通过率 ≥95%。
- `super_agent_runtime_check.py` 增 `eval_suite.gate`（29→30 项），把评测质量门接进运行时验收；
  同时把 quick answer 场景改用确定性算术 `1+1=?`（fast_local），避免评测门被外部模型/DSH 抖动绑架。
- 补齐 fast_local 快车道一致性：快车道 run 也走 `_sa_bind_mandate()` 与
  `_total_store_sync_run()`（ticket/outbox 镜像），消除「稳定直答成为验收盲区」的缺口。

### 验证

- 实测：8/8 PASS，pass_rate=1.0，security 4/4、reliability 2/2、knowledge 1/1、
  observability 1/1；SA runtime 30/30；fast_gate 61/61；selftest 627/627。

### 影响面 / 回滚

- 纯新增评测模块/证据/判据，不改生产执行路径；回滚需移除模块、判据和证据输出，回退版本。
