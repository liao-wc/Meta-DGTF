# App V2.16.73（2026-11-24）

## SA MCP 浏览器工具
- sa_mcp_server 增加 sa_browser_dom / sa_browser_click / sa_browser_type。
- browser_mcp 增加 creator_dom / creator_click / creator_type：在同一 browser-mcp 会话里认领标签、读 DOM、执行动作，避免跨进程 tab_id 失效。
- 实测 sa_browser_dom 成功返回固定创作者中心可见 DOM。
- 固定页：https://creator.douyin.com/creator-micro/home?enter_from=dou_web；不新开窗口。