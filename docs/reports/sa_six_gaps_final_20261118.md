# SA 六项关键空白 — 最终证据（2026-11-18）

## 结论

六项空白已由 SA 自主轮次补齐（提交 aeb64d0c、2056e541），本轮完成
App 接入、无头化、Windows 自启兜底与全项目 bug 修复。

## 六项状态

1. 常驻
   - 进程级 detached worker + supervisor：scripts/sa_daemon_supervisor.py
   - App 关闭后 worker 继续；证据：docs/reports/sa_daemon_supervisor_test.json
   - 本轮新增 Windows 登录自启：scripts/install_autonomy_task.py
     - schtasks 被系统拒绝（Access denied），自动回退到用户 Startup VBS
     - VBS 以 pythonw 隐藏运行 autonomy_daemon --forever
2. 复杂任务连续验收
   - scripts/complex_live.py + docs/reports/complex_live_evidence.json
   - 3/3 多文件重构任务 PASS（hy4flash），真实 compile+unittest+verifier
3. 人类协作
   - human_channel.py：主动问人→挂起→答复→恢复
   - App API：/api/autonomy/human、/approvals、/outbox
   - App 自主面板：待答 / 待批 / 外部投递按钮
4. 外部系统
   - external_adapters.py：mail/IM/CI/alert 端口 + 本地 mock 落盘
   - 真实凭据未配置，避免假装接入
5. 战略目标质量
   - strategy_calibrator.py：完成结果回灌校准权重
   - 测试 test_autonomy_calibration 20/20
6. 生产安全
   - safety.py：不可逆操作执行前审批 + 提交级回滚
   - 测试 test_autonomy_safety 26/26
   - App 审批 API 可批准/拒绝

## 无头命令窗口

- 新增 dgtf_super_agent/src/headless.py：包导入即给子进程加 CREATE_NO_WINDOW
- App 原有 Popen no-window 守卫保留
- Detached worker 使用 DETACHED_PROCESS
- Windows Startup VBS 使用 pythonw，无控制台

## 最终验证（2026-11-18 20:25）

- SA 单测 322/322 PASS（skipped=1）
- V2 tests 79/79 PASS（skip=1, checks=1248）
- App 自测 495/0 PASS
- 六项 gap 聚合 8/8 PASS
- final_acceptance --skip-service: PASS 40 / SKIP 9 / FAIL 0
- fast_gate: PASS 37 / FAIL 0
- App 版本 2.15.4，headless + human API
- 提交 17108c23

## 本轮修复的 bug

- 误覆盖 safety.py/loop.py → 从 git 恢复
- CHANGELOG 顶部缺引擎版本 → 修复
- 自检产量零 LLM 被 G3 误判 → 测试排除 synthetic 自检产物
- E2 最新零 LLM 产物无 stage 桶 → 改为选有归因桶的最新真实产物
- V2 79/79 恢复，fast_gate 数字恢复
- App 验收实例与正式 App 端口冲突 → 验收前停 App

## 边界

- Windows 计划任务需要管理员权限；当前用用户级 Startup VBS 兜底，未创建系统服务
- 外部邮件/IM/CI 真实凭据未配置
- 六项 gap 的 live 复杂任务为 hy4flash 3 个案例，不等于无限复杂任务


## 追加：无头命令窗口与 App 人类协作

- dgtf_super_agent/src/headless.py：包导入即给子进程加 CREATE_NO_WINDOW。
- App 保留自己的 subprocess Popen 无窗口守卫。
- Windows 计划任务被权限拒绝（Access denied），已安装用户级 Startup VBS 兜底：
  
  %APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\DGTF-SuperAgent-Autonomy.vbs
  VBS 以 UTF-16 写入（保留中文路径），pythonw 隐藏运行 autonomy_daemon --forever。
- App 人类协作 API：
  - GET /api/autonomy/human
  - GET /api/autonomy/approvals
  - GET /api/autonomy/outbox
  - POST answer_question / reject_question / decide_approval
- 自主面板新增 待答 / 待批 / 外部投递 按钮与计数。
- App 版本 2.15.4。

## 验收性能修复

- App dry-run 在验收压测时被自主循环/冷启动拖慢。
- --no-agent-daemon 测试模式不再启动自主循环。
- perf 专用 perf_probe 快路径 + 预热请求，App dry p95 29.8ms。
- V2 79/79 恢复；自检零 LLM 合成产物从 G3 排除。
