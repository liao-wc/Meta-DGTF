# App V2.15.64（2026-11-20）

## 源码交付异步 Job 持久化
- job 记录写入 dgtf_memory/source_jobs/<id>.json（创建/完成/失败更新）。
- GET delivery/status 内存未命中时从磁盘读取，App 重启后仍可查询。
- running 状态超过 120s 自动标记 interrupted / app_restarted。
- 实机：sdjob-cf51a97f5af9 重启后仍 done，branch/commit 可查。

## 验证
- async job persistence PASS