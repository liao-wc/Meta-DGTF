# App V2.15.9（2026-11-18）

## DSH 守护巡检纳入感知
- sensors 新增 dsh_guard：读取 dsh_guard.json / guard_receipt.json，
  监控 enabled/interval/last_tick/next_due/pending/completion。
- 异常：dsh_guard_stalled、dsh_guard_failed。
- policy 新增“恢复 DSH 守护巡检”目标。
- /api/autonomy/status 暴露 dsh_guard。
- 明确区分：
  - DSH guard = 巡检执行者（[DSH守护自动巡检]）
  - SA 外围 guard = 监督者（看 DSH/巡检是否停滞 + App/11 层）

## 验证
- SA 全量单测 339/339 PASS（skipped=1）
- fast_gate 37/0
- App 2.15.9
