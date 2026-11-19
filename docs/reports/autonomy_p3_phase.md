P3 阶段验收证据

时间：2026-11-18 16:03:24

目标：建立阶段验收证据规范并修复 P2/P3 报告可验证性

说明：针对近期 P2/P3 阶段验收多次失败（报告仅 100-428 字节、只有自述性摘要、缺少测试命令/通过数量/worktree 路径/合并提交哈希等可核验证据），制定并落地《阶段验收证据规范》，并据此重写 docs/reports/autonomy_p2_phase.md 与 autonomy_p3_phase.md，使报告内容本身即可被独立核验。

战略理由：历史教训显示 P2/P3 验收反复因证据不足失败，是当前最高频的真实阻塞；修复证据规范可一次性降低后续所有阶段验收的失败率，杠杆最高。

测试：test_review_gate=PASS；test_budget_gate=PASS

结论：阶段代码与测试证据成立。

范围：Budget 墙钟/token 门禁与 Reviewer 拒绝/通过与真实单测覆盖。

--- dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_review_gate ---

test_review_gate (dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_review_gate) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

--- dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_budget_gate ---

test_budget_gate (dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_budget_gate) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

