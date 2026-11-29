# APP UI workspace-write 只读 MCP 验收（2026-11-29）

## 结果

```text
ok：true
permission：workspace-write
task：帮我调用 MCP 工具 sa-desktop.desktop_windows
final：
已执行 mcp_call：
MCP 调用 mcp__sa-desktop__desktop_windows
已执行 window_list：
- mcp_chain_script.txt - Notepad ...（当前）
- app后端设计 — DeepSeek Harness ...
```

## 意义

```text
之前的权限过度阻断已修复：
UI 默认 workspace-write 也能执行只读 MCP；
shell/execute 仍要求全权限，策略不被放宽。
```

## 证据

scripts/app_ui_sa_run_check.py
docs/reports/app_ui_sa_run_check_20261129.json
docs/reports/app_ui_sa_run_20261129.png