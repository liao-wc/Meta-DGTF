# App V2.11.133 发布说明

日期：2026-11-13
主题：全量 21 套验收 21/21 PASS

## 结果

后台完整运行全量 21 套：

passed = 21
total = 21
ok = true

明细：

ui_contract / router / coordinator / session_permissions / llm_key /
runtime / browser / local_run / no_queue / main_no_queue / goal_scope /
worktree / v2 / team / team_unify / team_aggregation /
source_webhook / outbox_webhook / outbox_preflight /
github_outbound / feishu_outbound 全部 PASS。

关键耗时：

browser 21.7s
local_run 85.3s
no_queue 25.2s
worktree 36.5s
v2 22.1s
team 184.4s
team_aggregation 419.5s

## 说明

- 本地并发下限 2 与槽等待 180s 修复后，local_run 通过；
- team 真实写入 full-access 通过；
- team_aggregation 多子结果综合通过；
- 主会话/GUI 默认 now 插话；
- 子会话目标作用域与平台侧 goal auto-resume 通过。

版本号 2.11.132 → 2.11.133，缓存标记 2.11.133-full21。
