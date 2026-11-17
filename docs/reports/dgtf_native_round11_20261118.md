# DGTF 1:1 原生架构 · Round 11 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. Scheduler v2 费用/墙钟硬上限

- run_scheduler_v2 改为忠实复刻 Scheduler.run 的控制循环（analyze → plan → execute → validate → budget → absorb → record），
  在每次执行前增加 cost/wall 检查，执行后再次检查。
- 新增 max_cost_cny（默认 1.0 元）与 max_wall_s（默认 180s）：
  - 超限 status=blocked、error=cost_budget_exhausted / wall_budget_exhausted；
  - stop_reason 记录“费用预算耗尽/墙钟预算耗尽”；
  - 不再进入下一层，避免“先超支再报错”。
- 费用来源与 LayerScheduler 一致：LLMLayerExecutor.cost_cny（官方价格表）。
- 超限结果由 engine 记为失败 → policy 熔断/自动回退原引擎。

## 2. 验证

- native 单测 18/18 PASS（新增 Scheduler v2 cost cap）
- policy 单测 4/4 PASS
- native 门禁 16/16 PASS（新增 scheduler_cost_cap）
- SA 全量单测 266/266 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 3. 与目标新表述的关系

- “1:1 复刻”仍差：人工质量标签、默认接管、生产 answer_ready 口径、jump_count/1 份 state 差异。
- 性能/动态调优尚未开始；先把 native 预算硬上限补齐，避免后续舰队化调优时不可控成本。
- 下一轮优先：质量标签协议（人工/双盲）+ 默认接管小流量评估；之后再进入性能优化。

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 人工/双盲质量 | rubric 校准为合成，无人工标签 |
| 默认接管 | native_policy 默认 off |
| 生产答案口径 | answer_ready/closure 不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能优化 | 尚未开始 |

目标未完成，goal 继续 active。
