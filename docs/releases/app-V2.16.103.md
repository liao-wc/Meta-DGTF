# App V2.16.103（2026-11-24）

## 自动打开抖音创作者中心
- 新增 douyin_publisher.ensure_open：Edge 创作者窗口关闭时自动重新打开。
- API GET /api/self/douyin_open；聊天“打开抖音创作者中心”；MCP sa_douyin_open。
- 实测：窗口缺失时自动打开并恢复内容管理页。