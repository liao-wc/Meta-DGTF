# 稳定性闭环 — 第3轮：任务自愈、取消清理、模式契约

## 真实问题与修复

1. 团队任务板 stale
   - 2 pending + 1 claimed 超时，guard 报 team_tasks_stale。
   - 新增 team_tasks.reap_stale；autopilot 每30分钟清算；action=team_reap。
   - 实测清理3个陈旧任务，测试2 passed。

2. source_delivery 取消路径漏清理
   - 取消发生在 worktree 创建阶段时提前返回，cleanup_on_failure 未生效。
   - 修复：早退路径也写 cleaned_up=True。
   - test_source_delivery_cancel_test_command：passed。

3. fast_lane 绕过 mode 契约
   - opts.mock 任务仍被算术快车道短路，T3 auto→道生断言失败。
   - 修复：mock 任务跳过 fast_lane，走完整 mode 解析。
   - POST /api/tasks auto+mock：201，mode=daosheng，fused=true。
   - App selftest：622 PASS / 0 FAIL。

4. 证据陈旧
   - 刷新 fast_gate / engine_header / app_selftest / ui_all_views。
   - app_selftest 622/0；UI 16/16。
   - acceptance 证据仍低陈旧（未重跑全 acceptance）。

## 验证

- App 2.16.299，health warnings=[]。
- 最终全套：892 passed / 1 skipped / 0 failed（365s）。
- 能力矩阵：12/12 = 1.000。
- 余额 ¥10.39。
- guard project_ok=true；剩余 low/med：app_flapping（本轮重启）、
  external_automation_action、evidence_stale(acceptance)。

## 待处理

- 运行中旧 MCP 进程仍缺 UTF-8/freshness 新代码，需 DSH 重启。
- acceptance 全量证据未刷新。