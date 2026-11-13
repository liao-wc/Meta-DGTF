# App V2.11.126 发布说明

日期：2026-11-13
主题：Super Agent 全权限会话与消息不排队

## 改动

- 所有 Super Agent 受管会话统一切换 danger-full-access：
  - App 主会话 / 子会话 / 当前会话启动时 bootstrap；
  - 新子会话、新对话、/api/dsh/sessions/new 创建后立即切换；
  - 本地与 worktree 执行会话保持完全访问；
  - 新增：
    GET  /api/super_agent/session_permissions
    POST /api/super_agent/session_permissions/apply
- 本地对话消息默认不排队：
  - 每条消息使用独立 job_key，立即启动；
  - 不再返回 queued / queue_position；
  - 设置 DGTF_LOCAL_CHAT_QUEUE=1 可恢复旧串行队列。
- 新增验收：
  - super_agent_session_permissions_check.py；
  - super_agent_no_queue_check.py；
  - 全量验收加入对应检查。

## 验证

权限专项：

permissions.policy = danger-full-access
permissions.bootstrap = PASS
permissions.applied_rows = PASS

不排队专项：

no_queue.accepted = PASS
no_queue.not_queued = PASS
no_queue.independent_jobs = PASS
no_queue.finished = PASS

两条消息实测：

pending=true / queued=null / position=null
job_key 不同
最终 pending=false

## 注意

此前全量 17 套中 team 与 team_aggregation 受并发重启影响失败（15/17）；
本轮权限/不排队改动后需重新跑全量 19 套确认。

版本号 2.11.125 → 2.11.126，缓存标记 2.11.126-full-access-noqueue。
