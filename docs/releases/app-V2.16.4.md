# App V2.16.4（2026-11-23）

## 任务消费可见性与自动消费
- Agent 面板「消费者结果」区恢复「运行消费者」按钮（真正调用 /api/agent/run，不再走 DSH 对话）；
- 任务队列 tab 同时加载消费者结果，已消费任务不再因结果未加载而显示「待消费」；
- 总守护巡检 autopilot cycle 先执行 agent_worker.run_once + write_proposals，
  再做安全提案确认/修复：任务消费与提案闭环一起完成。

## 验证
- 线上 /api/agent/tasks 与 /api/agent/results 对照，唯一任务全部已消费；
- 手动「运行消费者」与总守护巡检 cycle 实测；
- fast_gate / 系统检查 / node --check。
