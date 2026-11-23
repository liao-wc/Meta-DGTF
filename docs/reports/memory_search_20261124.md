# SA 长期记忆检索（2026-11-24）

- 新增 memory_search：检索 facts / douyin plan / journal，按关键词命中数排序。
- API：GET /api/self/memory_search?q=抖音
- App 聊天：“还记得 抖音”
- MCP：sa_memory_search
- 能力审计新增 self_narrative / memory_search，44/44 通过。
- 实测“抖音 发布”返回 5 条相关记忆。
