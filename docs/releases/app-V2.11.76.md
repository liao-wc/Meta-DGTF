# App V2.11.76 发布说明

日期：2026-11-13
主题：基于 DeepSeek 开源 Super-agent 设计增强 App 运行可靠性

## 调研

- 阅读 DeepSeek Harness 开源 dsh-superagent 原型及设计文档：
  - docs/000-philosophy.md
  - docs/002-authorization.md
  - docs/003-execution.md
  - docs/007-architecture.md
- 结论与差距记录在 docs/super_agent_deepseek_research.md。

## 落地

- 统一任务增加 Ticket 字段：
  - attempt
  - max_attempts
  - ticket_stage
  - owner
- 卡死自动恢复：
  - watchdog 检测 local 任务 120 秒无进展或 300 秒超时；
  - 取消后切换新的 DSH 执行会话；
  - attempt < 2 时自动重试原任务；
  - 第二次仍卡死才标记失败。
- 新增 /api/super_agent/health：
  - DSH 健康、latest ticket、running jobs、ticket_stage 分布、总存储状态、watchdog 最近动作。
- 新增验收脚本：
  - scripts/super_agent_runtime_check.py
  - 检查 health、快速答复、ticket 字段、总存储计数。
- 版本号 2.11.75 → 2.11.76，缓存标记 2.11.76-superagent-reliability。

## 验证

- python -m py_compile server.py/total_store.py/runtime_check PASS；
- scripts/super_agent_runtime_check.py：全部检查 PASS；
- health.ok=true，ticket_stage=done，attempt=1，max_attempts=2；
- 总存储计数：sa_sessions=9513，dsh_conversations=283，app_records=5。

## 未完成

- 显式 Mandate/授权模型；
- 事务化 Outbox 与投递重试；
- Ticket 独立表持久化；
- 每 Ticket worker slot 配额和后台任务 30 分钟语义；
- 任务完成时间 p50/p95 指标。
