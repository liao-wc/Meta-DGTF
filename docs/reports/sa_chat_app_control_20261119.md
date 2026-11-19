# SA 对话控制 App：修复与验证（2026-11-19）

## 问题
用户在 SA 对话输入「打开SA面板」，模型回复「我无法操作界面」。

## 根因
1. preflight 只认「Super Agent 面板」，不认 SA 面板 / SA控制台 / SA总控。
2. /api/super_agent/unified/run 在 dispatch=true 时进入调度层，绕过了 deterministic App-control preflight。

## 修复
- preflight + server 同名逻辑新增别名：
  SA 面板 / SA面板 / SA 控制台 / SA控制台 / SA 总控 / SA总控
- unified/run 在进入 LLM/调度前先判 App 控制意图；命中即返回 kind=app_action、status=done，不再调用模型。
- 前端 startUnifiedSaHome 收到 app_action 后执行 _saControlExecuteAction。

## 真实验证
scripts/ui_sa_control_check.py：
- 打开 App
- 切到 Super Agent 对话
- 输入「打开SA面板」
- 调用 startRun
- 等待 view-agent active

结果：ok=true，sa_panel_opened=true。

API 验证：
kind=app_action
action.name=open_sheet
action.target=view-agent

## 说明
- 仅在 SA 面板 / unified/run 入口有效。
- DSH 原生 GUI 对话是独立会话，不会直接操作 App 前端。