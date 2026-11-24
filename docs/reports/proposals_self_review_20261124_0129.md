# DSH 提案逐条自审与复评报告

时间：2026-11-24T01:29:24+0800
范围：全部 pending 提案（默认不含已关闭知识提案）

## 汇总

- 审查对象：7（{"pending": 7}）
- 自动修复候选：1
- 需人工确认：6
- 已登记离线 A/B：0
- verdict：{"auto_fix_candidate": 1, "human_review": 6}
- risk：{"low": 1, "medium": 6}

## 高风险 / 需关注清单（含需人工确认与已登记离线 A/B）

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-1795434007443 | medium | human_review | 自主审视与优化提案 2026-11-23 19:37 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-1795434878035 | medium | human_review | 自主审视与优化提案 2026-11-23 19:50 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-1795439615229 | medium | human_review | 自主审视与优化提案 2026-11-23 21:11 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-1795442720241 | medium | human_review | 自主审视与优化提案 2026-11-23 22:02 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-1795443318145 | medium | human_review | 自主审视与优化提案 2026-11-23 22:12 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-1795443873496 | medium | human_review | 自主审视与优化提案 2026-11-23 22:22 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |

## 全部复评逐条结果

| ID | 状态 | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|---|
| prop-1795429831222 | pending | autopilot_self_learn | - | low | auto_fix_candidate | 是 | 自学习优化提案：docs/项目自检 2026-11-23 18:26 |
| prop-1795434007443 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 19:37 |
| prop-1795434878035 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 19:50 |
| prop-1795439615229 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 21:11 |
| prop-1795442720241 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 22:02 |
| prop-1795443318145 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 22:12 |
| prop-1795443873496 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-23 22:22 |

## 分析口径

- 默认只审 pending/human_confirmation_required；已关闭知识提案仅在 --include-closed 时只读单列，不重审、不写回，也不参与 pending 统计。
- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：未登记 -> needs_controlled_eval；已登记且成本/质量/失败边界齐全 -> controlled_eval_registered，按登记表执行离线 A/B。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
