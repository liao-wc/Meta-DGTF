# skip guard 学习闭环（relaxed 实验，2026-11-04）

> 用真实归档产物做零成本实验：先允许试探 skip，finalize 学到 unsafe，下一轮 guard 阻止。

## 结果

- 第一轮（relaxed）：planned skips = both；
- finalize 学到：
  - both threads=2、duel_suspensions=3、candidates=15、amps=1；
- guard: fact:both；
- 第二轮：planned skips = []（guard 生效）；
- 证据：docs/layer_scheduler_guard_replay_latest.json。

## 边界

- relaxed 是实验开关，生产默认关闭；
- 这不是 enforce，也不是在线行为改变；
- 只证明 guard 能把“误跳过”转成“未来不再跳”。
