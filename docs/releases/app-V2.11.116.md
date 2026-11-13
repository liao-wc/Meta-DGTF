# App V2.11.116 发布说明

日期：2026-11-13
主题：本地历史写锁与 Ticket 状态隔离补强

## 改动

- 新增 _LOCAL_HISTORY_LOCK，对本地会话历史执行串行 read-modify-write；
- 覆盖：
  - queued -> running；
  - waiting_slot；
  - 执行进度；
  - 终态 final/steps；
  - 异步追加。
- 修复：_entry_match 在定义前被调用，导致 queued 状态无法升级；
- 保留：
  - 每 Ticket job_key 队列隔离；
  - run_id 精确状态查询；
  - latest 只允许较新任务覆盖；
  - 本地槽泄漏 watchdog 自愈；
  - 显式 --token 写 .access_token。

## 验证

super_agent_local_run_check.py 全部 PASS：

- 第一任务 37.8s done，带 README 行号依据；
- 第二任务独立 done；
- run_status_isolated=true；
- ticket_isolation=true。

版本号 2.11.115 → 2.11.116，缓存标记 2.11.116-history-lock。
