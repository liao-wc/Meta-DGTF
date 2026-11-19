# App V2.15.37（2026-11-19）

## 权限门禁接入 ActionRuntime
- ActionRuntime 增加 permission，read-only 下 run_command 直接 blocked。
- unified/run 与 /api/sa/action/run 读取 payload/config/profile 推荐权限。
- 实测 read-only 执行命令 → ok=false, blocked=read_only_permission。
- App 档位 profile 与 DSH preset 已写入配置与 UI。

## 验证
- SA 全量 570/570
- App 自测 524/0
## DSH 复用增量
- agent_instructions / subagent_store / retention / spill / time_context。
- approval_gate / ask_user 语义进入 SA 工具层。
- 新增 28 项相关测试；全量 570 测试通过。