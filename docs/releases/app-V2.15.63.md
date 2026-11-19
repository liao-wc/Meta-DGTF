# App V2.15.63（2026-11-20）

## 源码交付异步 Job
- POST /api/super_agent/source/deliver 支持 async=true，立即返回 job。
- 新增 GET /api/super_agent/source/delivery/status?job_id= 查询状态/结果。
- 后台线程执行 deliver；内存保留最近 100 个 job。
- 解决高并发下 60s 客户端超时：提交 0.02s，32s 后 done。
- 实机：sdjob-e32d6cfeabaf → done，branch=autonomy/20261120-060843-bce9e3，commit=ebadd254ec89，主文件不存在。

## 验证
- async delivery PASS