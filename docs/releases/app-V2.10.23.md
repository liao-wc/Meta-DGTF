# App 2.10.23

日期：2026-11-11
类型：PATCH

## 主题

远程多步任务自主工具循环。

## 改动

- 远程模型可用时，多步任务优先进入 agent_loop。
- LLM tool_calls 解析，自主循环真实调用工具。
- 实测远程 agent_loop 调用 list_files / read_file 并完成 README 总结。
- agent_loop 硬超时保护。
- DSH 失败自动重试一次并回落。
- 自主调度反馈统计。
- 队列卡住任务恢复。

## 验证

- 远程 agent_loop 工具调用 PASS
- 单元测试 6/6 PASS
- App 全量检查 PASS
- Super Agent E2E PASS
- v2main UI E2E PASS
