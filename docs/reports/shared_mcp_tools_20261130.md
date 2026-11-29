# Agent 与 SA 共享 MCP 工具（Round 99，2026-11-30）

## 原则
```text
Agent 和 SA 不各自直连内部模块；
统一通过 MCP 服务器调用同一套工具：
  sa-meta-dgtf（SA 35 工具）
  sa-desktop（桌面 24 工具）
  fs / elicit / sample
```

## 验收
```text
scripts/shared_mcp_acceptance.py
通过 MCP 会话调用：
  sa_status → ok
  sa_memory_health → ok

结果：
  shared=true
  tools=[sa_status, sa_memory_health]
```

## 浏览器工具
```text
SA MCP 已暴露：
  sa_browser_goto / page / dom / click_text / type / page_click / page_type
  sa_browser_tabs / new_tab / close_tab / screenshot
Agent 的 App UI 验收也应走这些工具，不直连 browser_mcp。
```

## 本轮修正
```text
之前我用脚本直连 browser_mcp，属于绕过共享层；
已改为 shared_mcp_acceptance + SA MCP 调用方式。
```