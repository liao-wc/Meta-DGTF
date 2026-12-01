# 新目标第1轮：DSH MCP 批准后的自动验证关单

## 背景

- 用户批准重启 DSH 加载 sa_* MCP。
- 运行中的 DSH 不能从内部重启，需外部关窗。

## 实现

- 记录 dsh_mcp_restart_approval.json。
- next_actions 显示 approved_waiting_restart。
- verify_sa_mcp_gate.py 只认 dsh-desktop-host 主进程，避免子进程误判。
- autopilot 每600s 检测：新主进程 + sa_status 成功 → verified 回执 → 自动关闭门。
- 新增 action=dsh_gate 手动验收。
- App 2.16.242。

## 验证

- action=dsh_gate → verified=false，exit=4，status=pending_restart。
- next_actions：approved_waiting_restart。
- autonomy pending=0，health=[]。
- 误判修复：此前子进程被当成重启，已删除误回执并改为只认主进程。

## 待用户

- 手动关闭并重开 DSH。
- 之后 SA 自动验证 sa_* MCP 并关单，无需再次人工。