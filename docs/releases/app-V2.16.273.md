# Meta-DGTF App V2.16.273

## 失败反思周期化

- autopilot 每1800s 运行 derive_failure_lessons.py。
- 失败→教训→技能候选自动更新。
- autopilot status 暴露 last_failure_lessons。
- 新增 action=derive_failure_lessons。
