# App V2.15.21（2026-11-19）

## SA 控制：LLM + 受限工具混合路径
- 精确短句仍走 deterministic preflight，零模型成本。
- 模糊/复合 App 控制请求新增 LLM tool calling：
  open_sheet / refresh_all / goal_control / run_command。
- 工具参数经白名单校验；前端支持 app_actions 多动作顺序执行。
- 实测：
  - 打开SA面板 → app_action(open_sheet, view-agent)
  - 帮我把工作区切到SA面板那边 → app_actions(open_sheet, view-agent)

## 验证
- App 自测目标 509/0
- SA 全量目标 397/397