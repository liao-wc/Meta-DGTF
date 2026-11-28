# App 内 SA 对话调用 MCP（2026-11-29）

## 入口

```text
POST /api/super_agent/unified/run
payload：
  task：调用 MCP 工具 sa-desktop.desktop_windows
  dispatch：true
  native_control：true
  permission：danger-full-access
```

## 结果

```text
ok：true
status：done
backend：sa_core
stop_reason：ok
final：MCP 调用 mcp__sa-desktop__desktop_windows
  → 真实窗口列表：
    app后端设计 — DeepSeek Harness（当前）
    Nahimic
    Windows 输入体验
    Program Manager
```

## 新增 SA 原生工具

```text
mcp_call(server, tool, arguments, config)
fast_plan：调用 MCP 工具 <server>.<tool> [参数 {...}]
```

## 交叉证据

```text
独立外部客户端：handshake + 9 tools + windows
App MCP 端点：27 / 13 tools
互联网：curl.exe example.com → 200
```