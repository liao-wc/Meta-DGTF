# App V2.1.29 发布说明（2026-11-03）

> 类型：PATCH（事实题自动质量重试守卫与结果回写）。引擎 V2.2.124 不变。

## 1. 质量重试策略增强

`_watch_fact_quality_retry` 原有行为：事实题首跑 unverified 时自动补跑一次 web。
本次补齐工程守卫：

- **去重**：父任务已有 `quality_retry`/`retry_task_id`/已启动状态时不再重复触发；
- **低余额保护**：`runner.current_balance() < ¥0.5` 时跳过重试并写 `quality_retry=skipped:low_balance`；
- **状态回显**：watching/checking/not_needed/skipped/started/error 全生命周期写回父任务；
- **结果回写**：新增 `_watch_retry_outcome`，跟踪重试任务状态与产物质量，回写
  `quality_retry_state/quality/ready/verified`，不替换父产物；
- 仍只对事实题 unverified 触发，不自动加跑推理题（历史证据：加圈未提升）。

## 2. 验证

- App selftest **478/0**（新增重试守卫检查）；
- fast_gate / 一键验收见最新证据。
