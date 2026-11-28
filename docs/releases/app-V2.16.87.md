# App V2.16.87（2026-11-24）

## Watchdog 增强与审计 41 项
- watchdog 重启前会清理 stale pythonw server 进程，避免端口被占用时自动拉起失败。
- ensure_online 返回 killed_stale 列表。
- 能力审计新增 watchdog 模块与 watchdog:online 检查。
- 41/41 通过，100 分。