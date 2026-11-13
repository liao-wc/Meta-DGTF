# App V2.11.154 发布说明

日期：2026-11-14
主题：全量 24 套验收 24/24 PASS

## 结果

passed = 24
total = 24
ok = true

明细：

ui_contract / router / coordinator / session_permissions / llm_key /
runtime / browser / gui_auth / dsh_recovery / local_run / no_queue /
main_no_queue / send_idempotency / goal_scope / worktree / v2 /
team / team_unify / team_aggregation / source_webhook /
outbox_webhook / outbox_preflight / github_outbound /
feishu_outbound 全部 PASS。

关键耗时：

local_run 102.8s
worktree 48.7s
no_queue 46.0s
v2 26.6s
team 32.5s
team_aggregation 73.7s
browser 12.5s

## 意义

- 团队真实子会话、真实写入、多结果综合全部通过；
- 主会话直接插话、发送幂等、视图历史/来源/重试通过；
- GUI 自动授权、DSH 中断恢复、团队恢复重排队通过；
- 统一 KEY、动态协调、全权限、目标作用域均纳入门禁。

版本号 2.11.153 → 2.11.154，缓存标记 2.11.154-full24。
