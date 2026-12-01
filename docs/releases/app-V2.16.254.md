# Meta-DGTF App V2.16.254

## 真实轨迹→技能周期化

- autopilot 每3600s 运行 derive_trajectory_skills.py。
- 受控自迭代 docs-only 轨迹收敛为通用技能并去重。
- autopilot status 暴露 last_trajectory_skills。
- 新增 action=derive_trajectory_skills。
