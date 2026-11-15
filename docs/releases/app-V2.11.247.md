# App V2.11.247 发布说明

日期：2026-11-15
主题：死执行会话不再阻止自愈重提

## 改动

- `_super_agent_unified_recover` 本地分支：`running/queued` 且 `dsh_session_id` 含 `dead` 时，不再直接返回 `already_running`，而是继续执行“换新会话 + 重提任务”；
- 背景：`restart_recovery` 的合成记录 status=running、dsh_session_id=session-dead，恢复接口提前返回，状态永久停在 running；
- 版本 2.11.246 → 2.11.247。

## 验证

- `py_compile` 通过；重启后单独跑 `restart_recovery`。
