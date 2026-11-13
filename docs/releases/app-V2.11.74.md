# App V2.11.74 发布说明

日期：2026-11-13
主题：Super Agent 会话历史改为统一存储

## 改动

- 新增统一会话库：

  dgtf_memory/agent_console/sessions_unified.sqlite3

- 所有 Super Agent 本地会话历史写入同一 SQLite 表：
  - sid
  - updated_at
  - n
  - history（最近 30 条）
- load_session / save_session / list_sessions 改为统一库读写；
- 内存缓存 _SESSION_CACHE 同步更新；
- delete_session 同时删除统一库记录；
- 兼容旧 per-session JSON：
  - 首次使用后台迁移旧文件；
  - 迁移期间列表回退旧文件读取，不阻塞首屏；
  - 迁移完成后自动切到统一库。
- 版本号 2.11.73 → 2.11.74，缓存标记 2.11.74-session-store。

## 验证

- 已迁移 9516 个旧会话文件，统一库约 3.97 MB；
- 后续 list_sessions 约 0.01–0.02s；
- load/save/delete 测试通过；
- 后台迁移测试：迁移期间旧列表可用，迁移完成 flag=true；
- python -m py_compile agent_console.py/server.py PASS；
- node --check app.js PASS。
