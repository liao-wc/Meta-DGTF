# App V2.16.78（2026-11-24）

## APP 可以直接调用 SA MCP
- 新增 POST /api/self/sa_mcp：APP 作为 MCP client 调用自己的 sa_mcp_server。
- 新增 sa_capability_audit 工具（13 个工具）。
- 实测 POST 调用 sa_capability_audit / sa_quality_gate 返回正常。
- Day 02 仍停在抖音本人短信验证。