# App V2.15.20（2026-11-19）

## 修复：SA 说“我无法操作界面”
- unified/run 主入口在进入 LLM/调度前做确定性 App 控制 preflight。
- 新增别名：
  - SA 面板 / SA面板
  - SA 控制台 / SA控制台
  - SA 总控 / SA总控
- “打开SA面板”现在直接返回 app_action:
  open_sheet(view-agent)，由前端执行，不再交给模型拒绝。

## 验证
- API 实测 kind=app_action, action.open_sheet target=view-agent
