# APP UI 端到端 SA + MCP 验收（2026-11-29）

## 路径

```text
真实无头 Edge 打开 App（带 token）
→ 设置 #question：帮我调用 MCP 工具 sa-desktop.desktop_windows
→ 调用 UI 的 startUnifiedSaHome(task)
→ App /api/super_agent/unified/run
→ SA 原生 mcp_call
→ 返回 MCP 窗口列表
```

## 结果

```text
ok：true
final：
已执行 mcp_call：
MCP 调用 mcp__sa-desktop__desktop_windows
{"ok": true, "output": "{\"ok\": true, \"approval_required\": false,
 \"answer\": \"已执行 window_list：
- mcp_chain_script.txt - Notepad [296,144,979,650]（当前）
- app后端设计 — DeepSeek Harness [1003,166,534,607] ...
```

## 意义

```text
这是最终要求里的关键闭环：
用户在 APP 里发任务，
SA 在 APP 内执行 MCP 工具，
结果原样回显在 App 对话页。
```

## 证据

scripts/app_ui_sa_run_check.py
docs/reports/app_ui_sa_run_check_20261129.json
docs/reports/app_ui_sa_run_20261129.png