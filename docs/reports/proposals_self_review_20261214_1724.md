# DSH 提案逐条自审与复评报告

时间：2026-12-14T17:24:01+0800
范围：pending/human_confirmation_required 提案（closed/expired 只计数，不重审）

## 汇总

- 提案全量：280（pending 3 / closed 79 / expired 116 / 其他 82）
- 审查对象：3（{"pending": 3}）
- 历史已关闭知识观察项：73（只统计、不重审；本轮新收口 0）
- 自动修复候选：0
- 需人工确认：2
- 已登记离线 A/B：0
- verdict：{"human_review": 2, "needs_controlled_eval": 1}
- risk：{"medium": 3}

## 高风险 / 需关注清单（含需人工确认与已登记离线 A/B）

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-audit-026c5489a4 | medium | human_review | 重复题目需人工确认：28 组 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-kn-41fae34f0c61462b | medium | needs_controlled_eval | 技术知识待复评：更新日志 | DeepSeek API Docs | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界，并登记到 docs/controlled_eval_register.json |
| prop-manual-c89bc84af2 | medium | human_review | 真跑计量异常（llm_calls=0 但余额-¥1）与 solve/最终契约口径矛盾 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |

## 全部复评逐条结果

| ID | 状态 | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|---|
| prop-audit-026c5489a4 | pending | general | - | medium | human_review | 否 | 重复题目需人工确认：28 组 |
| prop-kn-41fae34f0c61462b | pending | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：更新日志 | DeepSeek API Docs |
| prop-manual-c89bc84af2 | pending | general | - | medium | human_review | 否 | 真跑计量异常（llm_calls=0 但余额-¥1）与 solve/最终契约口径矛盾 |

## 分析口径

- 默认只审 pending/human_confirmation_required；已关闭知识提案仅在 --include-closed 时只读单列，不重审、不写回，也不参与 pending 统计。
- `status_counts`/`total` 为全量扫描口径：closed、expired 等历史状态只计数，不代表待办；`pending` 才是本轮审查对象数。
- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：未登记 -> needs_controlled_eval；已登记且成本/质量/失败边界齐全 -> controlled_eval_registered，按登记表执行离线 A/B。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
