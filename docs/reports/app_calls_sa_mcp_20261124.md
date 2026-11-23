# APP 调用 SA MCP（2026-11-24）

## 目标

APP 不只会“提供”MCP server，也能主动调用自己的 MCP 工具。

## 接口

`POST /api/self/sa_mcp`

请求：

```json
{"tool": "sa_capability_audit", "args": {}}
```

返回：

```json
{"ok": true, "tool": "sa_capability_audit", "output": "..."}
```

## 机制

APP → MCPClient(stdio) → sa_mcp_server → tool → JSON 结果

## 可用工具

12 个工具 + 4 resources + 1 prompt；新增 `sa_capability_audit`。

## 边界

- 只调用 SA MCP server 已注册工具
- 不执行任意 shell
- 写操作仍受 App token/guard 保护
