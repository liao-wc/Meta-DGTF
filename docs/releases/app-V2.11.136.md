# App V2.11.136 发布说明

日期：2026-11-13
主题：DSH 进程崩溃/重启恢复

## 问题

DSH 进程在本轮完成前退出时：

- 未完成的工具的调用结果未知；
- unified run 可能长期停留在 running；
- 团队 submitting 行可能永久卡住；
- 用户只看到错误，没有自动恢复。

## 修复

- 新增 dgtf_app/dsh_recovery.py：
  - 识别 DSH 中断标记；
  - unified running/queued → interrupted；
  - 团队 submitting → failed(dsh_process_restart)；
  - pending 保留待重试；
  - 保留 final 并标注“结果未知，可重新发起”。
- watchdog 检测 DSH base 变化或 not_dsh→ok 自动恢复；
- 本地 chat 遇 DSH 断连标记 interrupted，不再当普通 error；
- 新增接口：
  GET  /api/super_agent/dsh_recovery
  POST /api/super_agent/dsh_recovery/recover
- 新增 super_agent_dsh_recovery_check.py 并加入全量门禁（23 套）。

## 验证

dsh_recovery：

recovery.marker = PASS
recovery.unified = PASS（2 条 running/queued → interrupted）
recovery.team = PASS（submitting → failed）
recovery.endpoint_get = PASS
recovery.endpoint_post = PASS

版本号 2.11.135 → 2.11.136，缓存标记 2.11.136-dsh-recovery。
