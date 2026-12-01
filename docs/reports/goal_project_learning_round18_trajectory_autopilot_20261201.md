# 新目标第18轮：真实轨迹技能周期化

## 实现

- autopilot 每3600s 运行 derive_trajectory_skills.py。
- docs-only 自迭代轨迹收敛为通用技能并去重。
- autopilot status 暴露 last_trajectory_skills。
- 新增 action=derive_trajectory_skills。
- App 2.16.254。

## 实测

- action=derive_trajectory_skills：ok=true，exit=0。
- skills before/after：total 30 / active 9 / candidate 4，无新增重复。
- last_trajectory_skills 有值。

## 结论

- 真实轨迹→技能已进入周期自动派生。