# DSH 提案逐条自审与复评报告

时间：2026-12-01T12:32:06+0800
范围：pending/human_confirmation_required 提案（closed/expired 只计数，不重审）

## 汇总

- 提案全量：278（pending 1 / closed 78 / expired 116 / 其他 83）
- 审查对象：1（{"pending": 1}）
- 历史已关闭知识观察项：73（只统计、不重审；本轮新收口 0）
- 自动修复候选：0
- 需人工确认：1
- 已登记离线 A/B：0
- verdict：{"human_review": 1}
- risk：{"medium": 1}

## 高风险 / 需关注清单（含需人工确认与已登记离线 A/B）

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-audit-08bec79a8c | medium | human_review | 产物库质量问题需人工确认：needs_evidence=5，unverified=190，answer_ready_false=204，missing_qual | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |

## 全部复评逐条结果

| ID | 状态 | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|---|
| prop-audit-08bec79a8c | pending | general | - | medium | human_review | 否 | 产物库质量问题需人工确认：needs_evidence=5，unverified=190，answer_ready_false=204，missing_quality=0 |

## 分析口径

- 默认只审 pending/human_confirmation_required；已关闭知识提案仅在 --include-closed 时只读单列，不重审、不写回，也不参与 pending 统计。
- `status_counts`/`total` 为全量扫描口径：closed、expired 等历史状态只计数，不代表待办；`pending` 才是本轮审查对象数。
- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：未登记 -> needs_controlled_eval；已登记且成本/质量/失败边界齐全 -> controlled_eval_registered，按登记表执行离线 A/B。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
