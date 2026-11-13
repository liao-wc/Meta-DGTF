# App V2.11.101 发布说明

日期：2026-11-13
主题：命令审批通过后自动重放

## 改动

- POST /api/super_agent/approvals/decide 增加 replay 控制：
  - replay 缺省 true；
  - replay=false 只批准不重放。
- approve 后：
  - 加入 600 秒临时允许；
  - 重新检查命令策略；
  - 自动创建统一 local 重放 Ticket：
    “人工已批准命令，请执行并返回输出：...”
  - 返回 replay_run。
- 重放 Ticket 走 DSH 本地执行，受命令策略/Worker 生命周期约束。
- 版本号 2.11.100 → 2.11.101，缓存标记 2.11.101-approval-replay。

## 验证

实机 allowlist 拦截与重放：

- 后台命令：
  Write-Output "approved-replay-ok"; Start-Sleep -Seconds 20
- 策略 not_allowlisted → kill → pending approval；
- approve(replay=true)：
  - approval status=approved
  - replay_run=sa-d96ac5b6bd
- 重放 Ticket 最终 done：
  final 含 approved-replay-ok
  退出码 0，耗时约 20 秒
- 测试后恢复 blocklist。

super_agent_runtime_check.py 全部 PASS
super_agent_ui_contract_check.py 全部 PASS
