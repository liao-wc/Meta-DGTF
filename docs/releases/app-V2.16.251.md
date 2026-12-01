# Meta-DGTF App V2.16.251

## 规则技能验证周期化

- autopilot 每3600s 运行 validate_rule_skills.py。
- 候选技能通过真实验证后自动晋升 active。
- autopilot status 暴露 last_skill_validate。
- 新增 action=validate_skills。
