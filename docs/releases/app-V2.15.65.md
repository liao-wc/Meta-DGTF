# App V2.15.65（2026-11-20）

## 异步 Job 列表 + 磁盘清理
- 新增 GET /api/super_agent/source/jobs?limit=N。
- 合并内存 job + dgtf_memory/source_jobs 记录，按创建时间倒序。
- job 文件自动清理：>7 天或 >200 条。
- 实机：8 天前 job 被清理；新 job 与持久化 job 可列出。

## 验证
- source jobs cleanup/list PASS