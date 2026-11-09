# 全链质量缺口分析（Round 226）

## 汇总

- total_packed：128
- raw_ready：12
- process_ready：40
- ready：10
- verified：1
- layer1_citations_positive：53
- recent rows：80

## Top flags

| flag | count |
|---|---|
| core_audit_gaps | 69 |
| all_closure_unavailable | 60 |
| duty_short | 46 |
| all_closure_gaps | 17 |
| probe_no_target_covered | 13 |
| action_incomplete | 9 |
| not_do_missing | 8 |
| position_all_same_structural | 7 |
| expand_imbalanced_benign | 4 |
| no_amp_at_all | 3 |
| no_amp_candidates | 3 |
| unsaid_overused(4) | 3 |

## 结论

- 当前质量瓶颈集中在 V1 链路的 audit/closure/duty 标志。
- 主链 V1 冻结，本轮不修改生产链。
- Super Agent 能力与 App 闭环不受该质量问题影响；真实全链 ready 仍需单独专项。

证据：reports/goal_quality_replay.json。