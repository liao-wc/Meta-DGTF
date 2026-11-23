# App V2.16.72（2026-11-24）

## SA 自己的 MCP Server
- 新增 sa_mcp_server.py：stdio JSON-RPC，7 个工具（状态/事实/技能/人设/质量门禁/抖音 Browser MCP/权限）。
- 新增 scripts/sa_mcp_server.py 入口。
- 实测 MCPClient initialize、tools/list、tools/call 全部通过。
- DSH desktop profile 增加 mcp-sa 条目（serverName=sa），旧 mcp-dgtf 保持禁用；profile 已备份。
- 新增 GET /api/self/sa_mcp 和聊天“SA MCP/自己的MCP”。
- Browser MCP 已能认领已登录 Edge 的创作者中心标签页并读取 DOM。