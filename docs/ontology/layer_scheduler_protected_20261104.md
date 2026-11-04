# Protected-layer 零成本复测（2026-11-04）

> 目标：让状态机只在**不丢张力/决策**时才跳过。

## 改动

- 修复 runtime view 读取：`after_layer` 现在把 View 对象转为 dict，
  之前引擎传的是对象，状态机看不到 0/1 的 amps/threads；
- both 跳过条件：无 tension_seen + 无题面冲突 + 无决策目标；
- all 跳过条件：无决策目标 + **无 tension_seen**；
- 三公式入口路线保留。

## 复测

- 20 份/80 entry：**planned_skips = 0**、risk_rows = 0；
- 说明：在当前引擎信号下，跳过 both/all 都会冒丢失张力的风险；
- 因此 **不启用 enforce**，保持 shadow。

## 结论

- 保护规则有效阻止了“丢张力/决策”的跳过；
- 但代价是省层收益归零；
- 这不是失败：它证明 v0 需要更强的语义状态信号，而不是硬省层。

## skip guard（自学习）

- finalize(views) 对账 shadow planned skip；
- 若被跳过的层实际有 threads/duels/decision/actions 等信号 → 写入 guard；
- 下一轮同 qtype/layer 直接 run，不再 skip；
- 单测通过；但 protected 规则下 replay 0 skip，guard 尚未被真实触发（C63 refuted）。
