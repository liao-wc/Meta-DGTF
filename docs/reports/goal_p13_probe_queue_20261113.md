# 目标轮 13 · 探针排队等待串行锁 + 卡死监控扩展

日期：2026-11-13 16:20（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：13

## 本轮状态

- 四层探针全量真跑（PID 22208，`--rounds 2 --timeout 1800`）已启动，但在入口处
  等待 `local_chain` 串行锁——锁被并行会话的 `final_acceptance.py --skip-service`（PID 13324）
  持有。该验收正在正常推进（已过 v2_tests，当前 `test_train_guard`），非卡死。
- 探针需等验收释放锁后才会开始 4 个 case（预计 40-80 分钟）。

## 本轮改动

- `scripts/acceptance_stall_guard.py`：卡死监控名单新增 `probe_layer_goals.py` 与
  `fact_corpus_batch.py` —— 这两类长跑进程（尤其等待串行锁/GPU 时）现在也会被
  `--stall` 采样识别，便于在排他窗口判断"排队中"与"真卡死"。

## 结论

- 本轮无发布门禁变化（acceptance 刷新不改变 FAIL 数：其质量子门仍红；probe 完成才会
  消掉「版本对齐/时序」两项 FAIL）。当前门禁维持 PASS 28 / FAIL 3。
- 探针已在队列中，将由串行锁保护的独占窗口自动执行；下一轮直接核验
  `outputs/_e2e_local/_layer_goals_probe_latest.json`（meta.engine_version 应为 V2.4.1、
  fail=0）并复跑发布门禁。

## 剩余（下一轮）

1. 核验四层 probe 证据并复跑发布门禁（预期 PASS 30 / FAIL 1-2）。
2. 事实语料战役（批跑器超时已修复，可安全长跑）。
3. acceptance 质量子门数据面。
4. 打标签 app-V2.11.x / V2.4.1。
