# App V2.15.70（2026-11-20）

## App 重启调用方审计
- /api/app/restart 写入 dgtf_memory/app_restart_caller.log。
- 字段：ts/iso/client/ua/referer/origin/reason/active/long_tasks/allowed。
- 被长任务拦截时记 allowed=false；允许重启时记 allowed=true。
- 实机：409 blocked → allowed=false；取消任务后 200 → allowed=true，服务重启。

## 验证
- restart caller log PASS