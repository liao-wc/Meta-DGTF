# Meta-DGTF App V2.16.250

## 规则→技能周期化

- autopilot 每3600s 运行 derive_rule_skills.py。
- 规则生成技能候选并去重。
- autopilot status 暴露 last_skill_derive。
- 新增 action=derive_skills。
