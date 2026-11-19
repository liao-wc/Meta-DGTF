# App V2.15.40（2026-11-19）

## 权限调用点全量传递 + DSH 复用面板
- backend_impls / planned_actions / executor_port 全部把 ctx/state 的 permission 传给 apply_action。
- command_policy 支持 permission。
- Super Agent 配置页新增 DSH 复用面板：profile/packages/skills/matrix/next。
- 实测：profile=desktop · packages=338 · imported_skills=4 · matrix implemented=18。

## 验证
- SA 全量目标 600+
- App 自测目标 539/0