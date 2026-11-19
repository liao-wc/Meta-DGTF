# App V2.15.24（2026-11-19）

## ActionRuntime 二阶段
- 可配置工具轮数 1-4；linked/compound 用配置轮数。
- 前端执行回执 POST /api/sa/action/ack，trace 记录 acks，ActionStats 统计 frontend|ack。
- command_policy 统一 whitelist/sandbox，执行结果写入 command|mode。
- trace_arch 记录 backend|name 统计；preferred_backend 从动态统计选择后端。
- /api/sa/action/run 支持 command_mode / max_tool_rounds / execute_commands。
- Super Agent 配置新增行动命令策略/执行开关/工具轮数。

## 验证
- SA 全量 411/411
- App 自测目标 515/0