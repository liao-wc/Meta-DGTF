# App V2.16.134（2026-11-28）

## 任务恢复修复
- 根因：recover_orphans 只改磁盘 live trace / 产物，没有写回内存 _tasks。
- 表现：App 重启后历史/产物有 interrupted，但 /api/tasks/<id> 仍 404。
- 修复：回填 interrupted 任务同时写回 _tasks（带 archive_log/archive_json）。
- 单测：伪造 live trace → recover → 内存可查、磁盘 live=false。