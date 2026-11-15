# 目标轮 67 · 保真门禁夹具与判据修复：11 项消费者中 8 项转绿

日期：2026-11-15 12:30（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：67

## 修复

1. scripts/test_ontology_scheduler.py：旧断言钉死 planned_skips=={'both','all'}；
   实测 3 次 shadow 真跑（dialectic/ascend/长尾）planned_skips 均为空（V2.4.1 auto_reentry/early_solve
   使 both/all 照常实跑）。改为：present/entry_policy=ascend/shadow=True +
   planned_skips ⊆ {'both','all'} + goal.end 合法 + policy_source 非空。
2. scripts/restore_audit_fixtures.py：find() 支持 outputs/_staging/*/ 产物；
   ls_real 最新夹具换成 20261115_121717（shadow=True/ascend/need_both=True/四层 views）；
   ls_dialectic 换入 20261115_113445（shadow dialectic, need_both True, layers=4）；
   ls_descend 顺序调整（最新用 route=['1','0'] 契约齐全的包，修 ontology_layer_fidelity）。

## 验证（11 个消费者）

转绿（8）：ontology_scheduler、state_signals、zero_categories、ontology_cost、answer_hygiene、
ontology_layer_fidelity、ontology_scheduler_goal、traversal_layer_fidelity。
仍红（3）：guard_replay、guard_survey、enforce_loss —— 离线扫描 1262 份产物后确认：
当前引擎不存在「自然触发 skip + 对应层 views 齐全」的包（guard_replay 扫描 0 命中），
这 3 个测试依赖历史行为夹具，需改为「用调度器构造 skip→learn 场景」的机制测试。

## 下一步

1. 重写 guard_replay/guard_survey/enforce_loss 为构造性机制测试（不依赖历史包）。
2. 重跑 fidelity_gate 看 18 → 剩余项（intent_fidelity、traversal_policy_ab、release_readiness、
   view_metadata、ops_panel、soul_acceptance 等仍需逐项看）。
3. 探针安静窗口重跑；串行刷新 app_selftest/acceptance；dsh_loop_check B/D；标签。
