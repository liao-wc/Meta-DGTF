# Meta-DGTF App V2.16.274

## 失败教训复现监测

- 新增 monitor_failure_lessons：只统计教训之后的新失败。
- 连续2次无复现 → status=validated；复现 → recurring。
- autopilot 派生后自动监测。
