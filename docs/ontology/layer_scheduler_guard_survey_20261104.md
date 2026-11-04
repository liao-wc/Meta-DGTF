# Guard survey（20 份输出 + 1 份真实 targeted，2026-11-04）

> 逐份 relaxed 试探 + finalize，统计不可跳层。

## 结果

- n=21（20 份 outputs + 1 份 targeted_real）；
- planned_skips_total = 1；
- learned_total = 1；
- guard：
  - fact:both = threads=2,duel_suspensions=3,candidates=15,amps=1；
- 说明：20 份输出未出现可试探跳过；唯一触发来自 targeted_real 的 fact 题；
- 证据：docs/layer_scheduler_guard_survey_latest.json。

## 结论

- 当前没有证据支持“生产可安全省层”；
- guard 已把该 qtype/layer 标记为不可跳；
- relaxed 仅实验，生产未启用。
