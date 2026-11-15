# App V2.11.246 发布说明

日期：2026-11-15
主题：本地自愈状态按 task 匹配

## 改动

- `_super_agent_unified_recover` 本地分支：恢复后状态轮询改用 `task` 匹配，不再带 `ticket_id`（合成恢复记录没有 ticket）；
- 背景：`restart_recovery` 套件恢复后状态长期 `running`，实际任务已完成但按 ticket 查不到；
- 版本 2.11.245 → 2.11.246。

## 验证

- `py_compile` 通过；重启后单独跑 `restart_recovery` 验证。
