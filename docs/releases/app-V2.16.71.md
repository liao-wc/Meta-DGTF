# App V2.16.71（2026-11-24）

## Browser MCP 与资料生效
- 接入本机 WorkBuddy browser-mcp：可列出已登录 Edge、认领现有创作者中心标签页、读取 DOM、执行 DOM 点击/输入。
- 固定页面：https://creator.douyin.com/creator-micro/home?enter_from=dou_web；不再新开窗口。
- 抖音名字/签名已生效：SA·Meta-DGTF / 我是本机智能体 SA，Meta-DGTF 本体；头像仍待补。
- 新增 GET /api/self/browser_mcp 和聊天“MCP/浏览器工具”查询；Self Kernel 增加 browser_mcp 能力。
- 质量门禁补充“AI生成内容”像素兜底，避免 app 进程 OCR 为空时漏检。