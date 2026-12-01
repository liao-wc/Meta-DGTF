# 新目标第8轮：规则→技能周期化

## 实现

- autopilot 每3600s 运行 derive_rule_skills.py。
- 规则生成技能候选并去重。
- autopilot status 暴露 last_skill_derive。
- 新增 action=derive_skills。
- App 2.16.250。

## 实测

- action=derive_skills：ok=true，exit=0。
- skills before/after：total 24 / active 7 / candidate 4，无重复。
- last_skill_derive 有值。

## 结论

- snapshot→rules→skill candidate→autopilot 周期闭环连通。