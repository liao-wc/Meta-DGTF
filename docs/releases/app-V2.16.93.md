# App V2.16.93（2026-11-24）

## Browser MCP 文本点击能力
- 新增 browser_mcp.creator_click_text：同一 MCP session 内抓 DOM、按可见文本找 node、立即点击，解决跨 session node_id 失效。
- 新增 MCP 工具 sa_browser_click_text。
- 实测不存在文本返回 text_not_found，不误点。
- Day02 短信验证仍等待本人输入。