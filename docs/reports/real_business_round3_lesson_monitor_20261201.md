# 新目标第3轮：失败教训复现监测

## 问题

- 教训只是记录，无法判断是否真正防止复现。
- 首版监测把“教训来源的旧失败”误判为复发。

## 实现

- failure_reflection.mark_check：checks/recurrence/status（observing→validated/recurring）。
- scripts/monitor_failure_lessons.py：
  只统计教训写入之后的新失败；同一 source_id 跳过。
  连续2次无复现 → validated；出现同类失败 → recurring。
- autopilot 派生后自动监测，status 增加 last_failure_monitor。
- 单测补齐：4 passed。

## 真实数据

- 7条历史 failed/rejected 教训：
  status=validated，checks=4，recurrence=0。
- 今日无同类新失败。

## 发布

- App 2.16.274 / 2.16.275