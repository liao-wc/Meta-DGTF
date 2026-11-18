# 外围自主层负责 11 层 + App（2026-11-18）

## 变更

外围自主层从“目标循环”升级为“架构与 App 的守护者”。

### 1. 11 层运行感知

sensors.collect 新增 architecture：

- 扫描 dgtf_memory/super_agent_runs/*/run.json（最近 12 个）
- 记录：status / audit / publication / acceptance / bad_layers / layers
- 异常类型：
  - arch_run_failed
  - arch_audit_failed
  - arch_publish_blocked
  - arch_acceptance_failed
  - arch_layer_error
- 写入 sensors.anomalies，policy 自动生成修复目标。

### 2. App 守护

新增 autonomy/guard.py：

- 检查 sensors.app（/api/health）
- App 掉线且冷却允许时，用 pythonw 无头启动 App
- 记录 guard.json（last_app_restart / last_actions / app_ok / arch_ok）
- 11 层异常不静默改代码，只升级为 arch_repair_required 目标

### 3. 职责边界

- App 内自主线程：app_repair=False，避免自己再拉起一个 App。
- 独立 daemon：app_repair=True，负责 App 掉线重启。
- 11 层修复由 policy/runner 执行，有审计/证据，不由 guard 静默修改。

### 4. 状态暴露

/api/autonomy/status 的 sensors 增加：

- architecture
- guard

## 验证

- test_autonomy_supervisor：3/3 PASS
  - 失败 11 层 run 被识别
  - App 重启有冷却
  - arch 异常生成修复目标
- 全量 SA 单测：待本轮最终数字
- fast_gate：待本轮最终数字

## 边界

- guard 只重启 App，不自动改 11 层代码。
- 11 层修复目标仍需 runner 执行并过 verifier。
- 测试临时 root 无 dgtf_app/server.py 时不会启动真实 App。


## 本轮监督抓到并修复的真实 bug

sensors.architecture 发现最近所有 11 层 run 的 acceptance=fail：
- 原因：pipeline 在 acceptance.accept 之前没有把 11 层写入 arch；
  acceptance 读到 layers=0，误判 acc.layers fail。
- 修复：accept 前先 arch["layers"] = _layer_rows(layers)。
- 影响：此前每个真实 run 都被标 acceptance fail；修复后新 run 可按真实层数验收。


## 追加：DSH 也纳入守护

SA 的可选后端/工具执行端 DSH 不是外部黑盒，而是外围自主层的被守护对象：

- sensors 新增 dsh：读取 /api/dsh/health，记录 ok/state/base/age/last_error；
  dsh_down 作为 high 异常。
- guard 新增 restart_dsh：
  - 仅当 App 在线且 DSH 不健康时尝试；
  - 先查 DeepSeek Harness.exe 进程，GUI 已在跑则不自作主张再拉；
  - 否则从 DGTF_DSH_EXE 或 LOCALAPPDATA 常见路径启动；
  - 300s 冷却，状态写 guard.json 的 last_dsh_restart。
- policy 新增“恢复 DSH 执行端”目标。
- App 内自主线程 repair_enabled=False，不重复重启；独立 daemon 负责。

验证：
- DSH 健康时 sensors.dsh.ok=true，state=ok。
- test_autonomy_supervisor 覆盖 restart_dsh 与冷却。


## 追加：DSH 自己的守护巡检也纳入感知

DSH 不只是被守护的执行端，它自己还有“DSH守护自动巡检”：
- App 的 dsh_guard_loop 每隔 interval（默认 12h）向 DSH 派发巡检任务；
- 巡检覆盖 fast_gate/file_integrity/app_version/secret_scan 等；
- 回执写 dgtf_memory/guard_receipt.json，报告写 docs/reports/patrol_*.md。

外层 autonomy sensors 新增 dsh_guard：
- enabled / interval / last_tick / age_s / next_due_at / checks
- last_result / last_error / pending_dispatch
- completion_status / completion_report
- stalled / ok

异常：
- dsh_guard_stalled：enabled 但 last_tick 超过 max(2*interval,900s)
- dsh_guard_failed：last_error 非空

policy 新增“恢复 DSH 守护巡检”目标。

职责区分：
- DSH guard = 巡检执行者（派发 DSH 巡检任务）
- SA 外围 guard = 监督者（看 DSH 健康 + DSH 巡检是否停滞；
  App/11 层/DSH 出问题才重启或立修复目标）
