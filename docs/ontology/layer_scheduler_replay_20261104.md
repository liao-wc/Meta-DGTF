# LayerScheduler 零成本 runtime replay（2026-11-04）

> 用已归档 packed 重放状态机的 shadow 决策；不重新跑引擎。

## 结果

- 最近 20 份产物，80 个 entry；
- qtype-aware 规则：**planned_skips = 19**；
- risk_rows = 0；
- 证据：docs/layer_scheduler_replay_latest.json。

## 解释

- 第一版 v0 规则 0 skip（过保守）；
- 加入 qtype（decision）后：19 skip / 0 risk；
  - 任一层出现 amps/threads 就把 tension_seen 置真；
  - all 又只在“无 tension 且非决策”才跳过；
  - 结果几乎全部 run。
- 所以不能宣称“运行时 shadow 已在省层”；
- 下一步：把 qtype 作为运行时状态传入引擎 hook；再做在线 shadow。

## 边界

- replay 是事后重放，不是在线执行；
- 0 skip 说明规则需要改进，不是质量证据；
- 零成本；未发版。
