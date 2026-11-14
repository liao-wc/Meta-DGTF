# App V2.11.212 发布说明

日期：2026-11-14
主题：陈旧本地任务键自愈

## 问题

全量验收后观察到：

dgtf_memory/agent_console/local_chat_jobs.json

残留 2 个 no_queue 任务键：

- active_jobs=2；
- /api/agent/local/jobs 返回空；
- 并发槽位被占，后续 no_queue/local_run 变慢或失败。

## 修复

watchdog 新增判断：

- 无排队任务；
- 本地任务键非空；
- 历史里没有任何 running 本地任务；

则视为 worker 丢失后的陈旧记录：

- 清除 _LOCAL_CHAT_JOBS / tickets / local/dsh 映射 / queue；
- 重建 BoundedSemaphore(max_concurrent)；
- 记录 local_stale_jobs_cleared 与 local_stale_jobs。

## 验证

py_compile 通过；重启后 active_jobs 预期归零，no_queue 专项复测待执行。

版本号 2.11.211 → 2.11.212，缓存标记 2.11.212-local-stale-reaper。
