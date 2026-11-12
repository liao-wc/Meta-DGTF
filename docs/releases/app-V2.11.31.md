# App 2.11.31

日期：2026-11-12
主题：Super Agent 调度台与服务状态机可视化

## UI 改动

- Agent 面板新增 Super Agent 调度台卡片；
- 顶部状态芯片：空闲 / 运行中 / 已完成；
- 子会话状态网格：子1/子2/子3 空闲/执行中/完成；
- 统一输出左对齐、突出展示；
- 元信息展示 DSH 地址、队列数、run_id、来源、执行模式；
- 每 1.5 秒实时刷新。

## Super Agent 设计

- 新增 `/api/agent/closed_loop/state`：状态机实时快照；
- 并行子会话调度状态统一展示；
- 统一输出优先展示本地 Super Agent 结果。

## 验证

- app_version_check：PASS
- app_full_check：PASS
- file_integrity_check：bad=0