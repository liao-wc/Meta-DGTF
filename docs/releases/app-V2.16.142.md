# App V2.16.142（2026-11-28）

## 自主记忆检索 API
- 新增 GET /api/autonomy/memory/search?q=&n=。
- 返回 MemoryStore 持久记忆，包含 lesson / dnt / engine / evidence。
- SA 可主动检索过去失败→修复经验，而非仅被动注入 planning context。