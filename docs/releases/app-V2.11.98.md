# App V2.11.98 发布说明

日期：2026-11-13
主题：命令审批流

## 改动

- total_store 新增 approvals 表；
- 命令策略拦截 job 时自动创建 approval：
  - job_id
  - session_id
  - command
  - reason
  - status=pending
- 新增接口：
  - GET /api/super_agent/approvals?status=pending
  - POST /api/super_agent/approvals/decide
- approve 后：
  - status=approved
  - decided_at/decided_by 写入
  - 命令加入 600 秒临时允许列表；
  - command_policy 返回 approved_commands；
- health/total_store 增加 approvals 计数；
- 验收新增 approvals.snapshot；
- 版本号 2.11.97 → 2.11.98，缓存标记 2.11.98-approval-flow。

## 验证

实机 allowlist 拦截测试：

- ping -n 60 被策略拦截并 kill；
- 自动生成 pending approval；
- POST approve 成功：
  status=approved
  approved_until=1794545720...
- command_policy 返回 approved_commands；
- 测试后恢复 blocklist。

super_agent_runtime_check.py 全部 PASS
super_agent_ui_contract_check.py 全部 PASS
