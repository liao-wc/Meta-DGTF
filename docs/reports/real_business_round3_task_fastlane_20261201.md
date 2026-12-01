# 真实业务第3轮：任务调度快车道

## 发现的问题

- 1+1 这类确定性算术任务进入完整道生四层引擎：
  运行超过120s，route=0,1,both,all，rounds=2，最终手动取消。

## 方案

- 新增 dgtf_app/task_fast_lane.py：确定性算术纯函数。
- engine_runner.start_local_answer_task：直接生成已完成任务 + 本地 md 产物。
- /api/tasks 在完整引擎之前命中快车道。
- 单元测试 3 passed。
- App 2.16.257。

## 真实验收

- 同一问题重新提交：
  SUBMIT_MS=108，fast_lane=local_arithmetic，status=done。
- /api/tasks/<id> 状态 done。
- /api/tasks/<id>/result 正文答案=2。
- health warnings=[]。

## 结论

- 简单业务任务不再浪费完整引擎时间/预算，问题闭环修复。