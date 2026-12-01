# 新目标第4轮：validated 教训晋升为可复用技能

## 实现

- failure_reflection.link_skill：教训关联技能。
- derive_failure_lessons 在 propose 后写回 skill_id。
- scripts/promote_validated_lessons.py：
  只处理 validated 教训；已 active 幂等跳过；否则两轮验证晋升。
- autopilot 失败反思三连：派生 → 监测 → 晋升。
- status 增加 last_lesson_promote。

## 真实数据

- 7 条 validated 教训全部关联并晋升。
- skills：total 36 / active 14 / candidate 4。
- 检索“M3 API probe failed tests_failed”：
  前3名为 active 失败教训技能。

## 发布

- App 2.16.276