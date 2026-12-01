# Meta-DGTF App V2.16.246

## 回退无效的 headless MCP 挂载

- 实测 headless profile 未加载 MCP：NO_SA_TOOL / NO_MCP_TOOLS。
- 回退 2.16.245 的 headless mcp-sa patch，避免保留假配置。
- DSH GUI 的 mcp-sa 配置保持不变。
