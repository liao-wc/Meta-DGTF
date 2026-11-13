# App V2.11.82 发布说明

日期：2026-11-13
主题：显式 Mandate 授权模型

## 改动

- 每个统一任务生成 Mandate：
  - mandate_id
  - ticket_id
  - actor
  - source
  - scope
  - reason
  - created
  - expires_at
  - status
- 允许来源：app / ui / dsh_current / dsh / api；
- 非法来源返回 unauthorized_source；
- 危险动作需显式确认：
  - 删除整个项目
  - 格式化磁盘
  - 清空总存储
  - 删除所有会话
  - rm -rf /
  - format c:
  - drop database
  - 未确认返回 dangerous_action_requires_confirmation
- mandates 持久化到 total_store；
- 新增接口：
  - GET /api/super_agent/mandates?limit=N
  - GET /api/super_agent/policy
- 验收脚本新增 Mandate 相关检查；
- 版本号 2.11.81 → 2.11.82，缓存标记 2.11.82-mandate。

## 验证

super_agent_runtime_check.py 全部 PASS：

- mandate.attached：source=app, scope=workspace, status=active
- mandates.persisted：按 ticket_id 可查
- mandate.source_denied：untrusted → unauthorized_source
- mandate.dangerous_denied：→ dangerous_action_requires_confirmation
- total_store mandates=1
- 其余 ticket/metrics/outbox 检查继续通过
