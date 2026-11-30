# 目标第2轮补充：不是所有任务都走 DSH

## 路由策略

- 普通本地动作：actions / planned_actions / engine / mission 优先。
- 显式 DSH、浏览器/GUI、隔离会话、复杂代理、项目分析、代码修复：DSH 优先。
- DSH 保留为兜底，不再无条件抢占所有动手任务。

## 验证

- test_dsh_isolated_priority.py：4 passed
- 简单读取动作链首不是 dsh
- DSH 特定任务链首仍是 dsh
- watchdog tick 忙时跳过重活，目标秒级
