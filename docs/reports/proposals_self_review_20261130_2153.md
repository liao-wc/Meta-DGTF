# DSH 提案逐条自审与复评报告

时间：2026-11-30T21:53:00+0800
范围：pending/human_confirmation_required 提案（closed/expired 只计数，不重审）

## 汇总

- 提案全量：273（pending 8 / closed 78 / expired 114 / 其他 73）
- 审查对象：8（{"pending": 8}）
- 历史已关闭知识观察项：73（只统计、不重审；本轮新收口 0）
- 自动修复候选：1
- 需人工确认：5
- 已登记离线 A/B：0
- verdict：{"auto_fix_candidate": 1, "human_review": 5, "needs_controlled_eval": 2}
- risk：{"low": 1, "medium": 7}

## 高风险 / 需关注清单（含需人工确认与已登记离线 A/B）

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-1795836326928 | medium | human_review | 自主审视与优化提案 2026-11-28 11:23 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-026c5489a4 | medium | human_review | 重复题目需人工确认：20 组 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-08bec79a8c | medium | human_review | 产物库质量问题需人工确认：needs_evidence=5，unverified=182，answer_ready_false=196，missing_qual | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-b76c48149b | medium | human_review | 异常 run 需人工确认：error=27，interrupted=59 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-ecf787090a | medium | human_review | 产物配对缺口需人工确认：md 无 packed=1331，packed 无 md=39 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-kn-5250279f5734d165 | medium | needs_controlled_eval | 技术知识待复评：luanyujia-workbench/13-公开情报/DeepSeek-更新追踪.md at main · mashanglinyu/luan | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界，并登记到 docs/controlled_eval_register.json |
| prop-kn-e7a9bfed2bca6d3a | medium | needs_controlled_eval | 技术知识待复评：翻译模型目录核对（2026-09-12） | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界，并登记到 docs/controlled_eval_register.json |

## 全部复评逐条结果

| ID | 状态 | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|---|
| prop-1795836001537 | pending | autopilot_self_learn | - | low | auto_fix_candidate | 是 | 自学习优化提案：docs/项目自检 2026-11-28 11:18 |
| prop-1795836326928 | pending | general | - | medium | human_review | 否 | 自主审视与优化提案 2026-11-28 11:23 |
| prop-audit-026c5489a4 | pending | general | - | medium | human_review | 否 | 重复题目需人工确认：20 组 |
| prop-audit-08bec79a8c | pending | general | - | medium | human_review | 否 | 产物库质量问题需人工确认：needs_evidence=5，unverified=182，answer_ready_false=196，missing_quality=0 |
| prop-audit-b76c48149b | pending | general | - | medium | human_review | 否 | 异常 run 需人工确认：error=27，interrupted=59 |
| prop-audit-ecf787090a | pending | general | - | medium | human_review | 否 | 产物配对缺口需人工确认：md 无 packed=1331，packed 无 md=39 |
| prop-kn-5250279f5734d165 | pending | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：luanyujia-workbench/13-公开情报/DeepSeek-更新追踪.md at main · mashanglinyu/luanyujia-workbench |
| prop-kn-e7a9bfed2bca6d3a | pending | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：翻译模型目录核对（2026-09-12） |

## 分析口径

- 默认只审 pending/human_confirmation_required；已关闭知识提案仅在 --include-closed 时只读单列，不重审、不写回，也不参与 pending 统计。
- `status_counts`/`total` 为全量扫描口径：closed、expired 等历史状态只计数，不代表待办；`pending` 才是本轮审查对象数。
- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：未登记 -> needs_controlled_eval；已登记且成本/质量/失败边界齐全 -> controlled_eval_registered，按登记表执行离线 A/B。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
