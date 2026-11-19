# 为什么是 LLM+工具，而不是纯硬编码（2026-11-19）

## 结论
已经改成混合式：

- 明确短句：deterministic fast path（零模型成本、零幻觉）
- 模糊/复合控制：LLM tool calling（受限工具 schema）

## 旧实现的问题
纯 deterministic：
- 快、稳、可测
- 但只覆盖固定句式，换个说法就退化成普通聊天

纯 LLM：
- 能理解自然语言
- 但可能拒绝、幻觉出不存在的 UI、产生不必要成本
- 需要工具执行与权限边界

## 现在的实现
1. preflight 命中固定句式 -> app_action
2. 未命中但像 App 控制 -> LLM 选择工具
3. 工具仅限：
   - open_sheet（枚举视图）
   - refresh_all
   - goal_control(pause/resume)
   - run_command（仅 executor_port 白名单）
4. 模型返回的 tool_calls 逐个通过 validate_tool_call；
   非法 target/危险 command 直接拒绝。
5. 前端 startUnifiedSaHome 消费：
   - app_action：执行一个
   - app_actions：按顺序执行多个

## 实测
精确句：
打开SA面板 => kind=app_action, open_sheet(view-agent)

模糊句：
帮我把工作区切到SA面板那边 => kind=app_actions,
actions=[open_sheet(view-agent)], final=已执行 App 控制

说明 LLM 路径确实在工作，而不是只有硬编码。

## 边界
- 当前是单轮工具选择，最多 4 个动作；不是无限 tool loop。
- run_command 默认 dry-run；execute_commands=true 才执行白名单命令。
- 前端只执行 UI 动作（open_sheet/refresh/goal）；命令结果由后端返回。
- LLM 路径依赖远程 API key；失败自动回落普通聊天。
- DSH 原生 GUI 对话不在此路径。