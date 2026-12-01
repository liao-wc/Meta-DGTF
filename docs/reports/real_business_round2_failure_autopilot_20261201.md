# 新目标第2轮：失败反思周期化

## 实现

- autopilot 每1800s 运行 derive_failure_lessons.py。
- 从真实任务/自迭代失败更新教训与技能候选。
- autopilot status 暴露 last_failure_lessons。
- 新增 action=derive_failure_lessons。
- App 2.16.273。

## 实测

- action=derive_failure_lessons：ok=true，exit=0。
- 7条教训重新派生全部去重（deduplicated=true）。
- skills 保持 total36 / active9 / candidate9。
- last_failure_lessons 有值。
- health 冷启动后正常。

## 闭环

真实失败 → 教训 → 技能候选 → governor 检索；
派生已进入 autopilot 周期。