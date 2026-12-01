# 稳定性闭环 — 第4轮：真实失败清理与端到端验收

## 真实失败与修复

1. source_delivery 取消路径漏清理
   - 取消发生在 worktree 创建阶段时提前 return，cleanup_on_failure 未执行。
   - 修复：早退路径写 cleaned_up=True。
   - test_source_delivery_cancel_test_command：passed。

2. fast_lane 绕过 mode 契约
   - opts.mock 任务仍被算术快车道短路，App selftest T3 auto→道生断言失败。
   - 修复：mock 任务跳过 fast_lane，走完整 mode 解析。
   - POST /api/tasks auto+mock：201，mode=daosheng，fused=true。

3. 证据刷新
   - fast_gate / engine_header / app_selftest / ui_all_views 已刷新。
   - app_selftest：622 PASS / 0 FAIL。
   - UI：16/16。

## 验证

- App 2.16.299，health warnings=[]。
- 全套测试：892 passed / 1 skipped / 0 failed（365s）。
- 能力矩阵：12/12 = 1.000。
- 余额约 ¥10.39。
- guard project_ok=true。

## 进行中

- 完整 final_acceptance 正在后台运行，用于刷新 acceptance 证据。
- 仍有 low/med 外部自动化动作，guard 会在静默30分钟后自动结案；
  备份口令项仍等待人工决定。

## 待处理

- 旧 MCP 进程仍需 DSH 重启加载 UTF-8/freshness 新代码。