# 目标轮 7 · 并发 PID 判定与保真门禁恢复

日期：2026-11-13 15:36（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：7

## 本轮定位并修复的三个根因（提交 f59a2ef）

1. **Windows 上 QuestionLock 的 PID 存活判定会发送 Ctrl+C**
   - 现象：fidelity_gate 调用 test_concurrency 时父进程稳定收到 KeyboardInterrupt（两种运行方式、三种进程上下文均复现）。
   - 根因：`dgtf_engine/dgtf_v2/concurrency.py` 用 `os.kill(pid, 0)` 判存活；
     Windows 下 `CTRL_C_EVENT == 0`，Python 会把它当作「向控制台进程组发 Ctrl+C」，连带打断父进程。
   - 修复：新增跨平台 `_pid_alive()`，Windows 走 `ctypes OpenProcess(0x1000)` 判句柄。
2. **test_concurrency.py 是硬编码 FAIL 桩**
   - 无论断言结果都打印 `TOTAL 0 FAIL ...`，导致保真门禁该项永远判红。
   - 修复：改为真实 4 项断言（同题互斥/异题并行/释放后重取）并据此计数与退出码。
3. **fidelity_gate.py 在证据落盘前因 GBK 编码崩溃**
   - 现象：门禁跑完 377 项后才 `UnicodeEncodeError: 'gbk' codec ...`，证据文件永远不更新（长期停在 2026-11-09）。
   - 修复：脚本入口把 stdout/stderr 强制 `utf-8/errors=replace`。

## 验证

| 项目 | 结果 |
|---|---|
| 子进程内调用 test_concurrency（原复现条件） | **RC=0，4/4 PASS，无 KeyboardInterrupt** |
| 保真门禁证据 | **已刷新**：ts=2026-11-13 15:30:21，pass=377、fail=18、ok=false（此前 99h 未更新） |
| 发布门禁 --pre-tag | **PASS 28 / FAIL 4 / N/A 3**（轮 6 为 27/4） |
| 剩余 FAIL | acceptance 未全绿 + acceptance/probe 时序；fidelity ok=false（18 项）；probe 仍 V2.3.1 |

## 保真门禁 18 项失败清单（下一轮目标）

intent_fidelity、intent_holdout、standalone_synthesize_cli、external_validation_app、gsm8k_slice、
coverage_matrix、release_docs_consistency、external_benchmark_latest、release_2_4_1、
browser_e2e_gate、app_version_ack、engine_locked_budget、readout_catalog、big_spiral_real、
readout_repair、soul_acceptance、zero_cloud_e2e、readout_visit_contract。

其中 release_docs_consistency / release_2_4_1 / app_version_ack / browser_e2e_gate 属发布与
验收工具链问题（可优先修）；intent_fidelity / intent_holdout / gsm8k_slice 属模型能力面。

## 剩余（下一轮）

1. 逐项修保真门禁 18 项；优先发布工具链类（release_docs_consistency、release_2_4_1、app_version_ack、browser_e2e_gate）。
2. acceptance 质量子门（replay_guard/process_gate）数据战役。
3. probe 按 V2.4.1 重跑（并行会话 fresh-playbook 进行中）。
4. 发布门禁冲 PASS 30+；打标签 app-V2.11.113 / V2.4.1。
