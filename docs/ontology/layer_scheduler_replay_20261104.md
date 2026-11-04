# LayerScheduler 零成本 runtime replay（2026-11-04）

> 用已归档 packed 重放状态机的 shadow 决策；不重新跑引擎。

## 结果

- 最近 20 份产物，80 个 entry；
- **planned_skips = 0**；
- risk_rows = 0；
- 证据：docs/layer_scheduler_replay_latest.json。

## 解释

- 这不代表状态机无效，而是 **v0 规则过于保守**：
  - 任一层出现 amps/threads 就把 tension_seen 置真；
  - all 又只在“无 tension 且非决策”才跳过；
  - 结果几乎全部 run。
- 所以不能宣称“运行时 shadow 已在省层”；
- 下一步应基于题型/目标路线细化 need_both/need_all，而不是只看已有 amps。

## 边界

- replay 是事后重放，不是在线执行；
- 0 skip 说明规则需要改进，不是质量证据；
- 零成本；未发版。
