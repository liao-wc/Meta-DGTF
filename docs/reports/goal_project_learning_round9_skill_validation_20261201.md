# 新目标第9轮：规则技能真实验证与晋升

## 新增

- scripts/validate_rule_skills.py。
- 对“规则执行：*”候选技能，按真实项目证据执行2轮独立验证。
- 通过则调用 skill_lifecycle.validate 晋升。

## 验证证据

- coverage_gaps=[dsh_mcp]。
- active_rules=[rule-coverage-gap-5d9fe133]。
- coverage_ratio=0.929。

## 结果

- skill-4e8e00b4a8「规则执行：覆盖缺口保持直证门」。
- final_status=active。
- skills：total 24 / active 8 / candidate 3。

## 结论

- 规则→技能候选→真实验证→晋升闭环连通。