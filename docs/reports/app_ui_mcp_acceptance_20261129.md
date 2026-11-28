# App UI 端到端 MCP 对话验收（2026-11-29）

## 操作

```text
headless 浏览器打开 App UI（token 认证）
填写 #question：调用 MCP 工具 sa-desktop.desktop_windows
点击 #run-btn

截图：docs/reports/app_ui_mcp_20261129.png
```

## UI 提交结果

```text
async run id：sa-b22d8ba5ae
task：调用 MCP 工具 sa-desktop.desktop_windows
status：done
backend：sa_core
final：MCP 调用 mcp__sa-desktop__desktop_windows
真实窗口：
  app后端设计 — DeepSeek Harness（当前）
  Nahimic
  Windows 输入体验
  Program Manager
```

## 证据

```text
dgtf_memory/agent_console/async_runs/sa-b22d8ba5ae.json
dgtf_memory/action_traces/arch-sa-b22d8ba5ae.json
```

## 说明

截图显示 App 页面与已填入的 MCP 任务；点击开跑后，
同一次提交在 App 异步运行记录中完成并返回真实窗口列表。