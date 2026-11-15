# 目标轮 61 · fidelity 夹具恢复脚本与验证（部分转绿）

日期：2026-11-15 11:26（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：61

## 新增

- scripts/restore_audit_fixtures.py：从 outputs(_e2e_local) 的真实产物按断言挑选并复制到
  _audit_tmp/ls_{real,descend,ascend,dialectic}_artifacts；每次先清空旧夹具并按 picks 顺序
  递增 mtime（消费者取「最新一份」）。

## 验证（11 个消费者）

已转绿：test_zero_categories、test_ontology_cost、test_ontology_scheduler_goal、
test_answer_hygiene、traversal_layer_fidelity。
仍红：
- test_ontology_scheduler：entry_policy/planned_skips 已对，但 shadow 需 True（当前真实包是 enforce 模式）。
- test_state_signals：zero=process_cut 合法，但 need_both 需 True（当前最新包为 False）。
- test_ontology_layer_fidelity：descend 夹具逐层 view+contract 不齐。
- test_layer_scheduler_guard_replay / guard_survey / enforce_loss：需要「shadow 调度器真跑」的夹具包
  （guard 学习闭环 21 份、skip→learn→no-skip 轨迹），现有 outputs 里没有。

## 结论

剩余 4 类夹具必须用引擎 shadow 模式真跑生成（DGTF_LAYER_SCHEDULER=off + traversal_policy=ascend），
或按 guard 学习轨迹重放构造；不能靠复制现有 enforce 模式包。

## 探针

- PID 18144 CASE route=0 已跑 21 分钟（1800s 上限临近）；若超时需安静窗口重跑。
