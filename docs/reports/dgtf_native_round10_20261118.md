# DGTF 1:1 原生架构 · Round 10 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 10 增加质量 rubric 校准与费用硬上限。

## 1. 质量 rubric 校准

新增 scripts/quality_calibration.py，用合成/真实样本验证评分单调性：

| 样本 | 分数 | 等级 |
|---|---|---|
| good_native（完整答案+六件套+四层 artifacts+root_done） | 95 | A |
| process_text（“我先读取文件…”） | 15 | D |
| empty | 0 | D |
| production_pack（最近一份有 answer_summary 的包） | 32 | D |

- 合成好坏样本排序正确；生产包低分主要因缺 closure/evidence，说明 rubric 对生产包偏严。
- 仍不是人工/双盲质量评分；只是 rubric 校准证据。
- 证据：docs/reports/quality_calibration_r10.json

## 2. 费用硬上限

- LLMLayerExecutor 用 cost_dashboard 官方价格表累计 self.cost_cny（cache hit/miss/output）。
- DGTFNativeRuntime 新增 max_cost_cny（默认 1.0 元，可 ctx.max_cost_cny / native_max_cost_cny / DGTF_SA_NATIVE_MAX_COST_CNY 覆盖）：
  - 层前/层后检查；超限 status=blocked、error=cost_budget_exhausted；
  - 与 max_wall_s、Budget(calls/tokens/rounds) 共同组成硬上限。
- 费用超限会被 engine 记为失败 → policy 熔断/自动回退。
- Scheduler v2 控制面尚未在层间强制 cost cap（已记录为缺口）。

## 3. 验证

- native 单测 17/17 PASS（新增 cost budget、quality calibration）
- policy 单测 4/4 PASS
- native 门禁 15/15 PASS
- SA 全量单测 265/265 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 质量评分客观性 | 合成校准，无人工/双盲标签；对生产包偏严 |
| 默认接管 | native_policy 默认 off |
| 费用硬上限覆盖 | LayerScheduler 已限；Scheduler v2 尚无层间 cost cap |
| 生产样例 | answer_ready/closure 口径不统一 |
| jump_count/1 份 state 差异 | 仍未逐包解释 |

目标未完成，goal 继续 active。下一轮：Scheduler v2 费用上限 + 生产/人工质量标签采样。
