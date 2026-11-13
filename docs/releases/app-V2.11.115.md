# App V2.11.115 发布说明

日期：2026-11-13
主题：本地任务按 Ticket 隔离队列与 latest

## 改动

- 本地执行新增 job_key：
  sa-job-<ticket>
- 每个 Ticket 使用独立：
  - 本地活跃标记；
  - 本地队列；
  - 取消映射；
  - DSH 会话映射。
- 不再共用 super-agent-main 的单一本地队列；
- 本地任务状态查询支持 run_id：
  GET /api/super_agent/unified/status?run_id=sa-...
- latest 更新规则：
  - 只有较新创建的任务可以覆盖 latest；
  - 旧任务完成时写入 runs 历史，不再覆盖当前最新任务。
- 取消按 job_key 查找并取消对应 DSH 会话。
- 保留 watchdog 对并发槽泄漏的自愈；
- 保留显式 --token 启动时写 .access_token。

## 验证

- 本地双任务验收 PASS：
  - 第一任务 62.9s done；
  - 第二任务独立 done；
  - multi_task.run_status_isolated=true；
  - multi_task.ticket_isolation=true。
- V2 证据型回答 PASS；
- worktree patch/cleanup/apply PASS；
- 浏览器 PASS；
- 团队单独复测 PASS（children_done=3）；
- 全量 13 套在并发重启环境下为 12/13，缺失项为团队验收被服务重启打断。

版本号 2.11.114 → 2.11.115，缓存标记 2.11.115-ticket-queue。
