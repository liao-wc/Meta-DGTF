# 新目标第10轮：规则技能验证周期化

## 实现

- autopilot 每3600s 运行 validate_rule_skills.py。
- 候选技能真实验证后自动晋升 active。
- autopilot status 暴露 last_skill_validate。
- 新增 action=validate_skills。
- App 2.16.251。

## 实测

- action=validate_skills：ok=true，exit=0。
- candidates=0（当前候选中没有“规则执行：”技能，已晋升）。
- last_skill_validate 有值。
- skills total 24 / active 8 / candidate 3。

## 结论

- 规则技能验证进入周期自动执行。