# App V2.1.30 发布说明（2026-11-03）

> 类型：PATCH（任务头显示自动质量重试状态/结果）。引擎 V2.2.124 不变。

## 1. 质量重试可见性

- App 2.1.29 已让事实题 web-retry 回写父任务 `quality_retry_state` 等字段；
- 本版在任务头新增「质量重试 · …」chip：
  - watching / checking / not_needed / skipped / started / error / retry_done 等状态；
  - 重试产物质量 `quality_retry_quality/ready/verified` 同步显示；
  - tooltip 带 retry_task_id 与完整状态，便于排查；
- 让自动重试策略从“后台发生”变为默认可见。

## 2. 验证

- App selftest **479/0**（新增任务头 retry chip 检查）；
- fast_gate / 一键验收见最新证据。
