# 真实业务第9轮：任务队列异常恢复

## 发现的问题

1. retry 直接调用完整引擎，绕过算术快车道。
2. 取消任务后出现 cancelled=true / error=已手动终止，但 status 永远 running；retry 返回409。
3. 首版取消看门狗只在 pid 存在时启动；刚提交任务 pid 为空时不收敛。

## 修复

- 提取 _task_fast_lane_start，POST /api/tasks 与 retry 共用。
- cancel_task 无条件启动 4s 看门狗；_run 未收尾则强制 cancelled+归档。
- _finalize 防重复取消归档。
- App 2.16.261 / 262 / 263。

## 真实验收

- 提交“队列恢复验证二：只回答数字 789”。
- cancel ok。
- WAIT 0/1/2 running，WAIT 3 cancelled。
- retry 返回新任务 running。
- 新任务 cancel 后 3s 收敛为 cancelled。
- health warnings=[]。

## 结论

- 任务取消状态不再悬挂，retry 可用；快车道覆盖重试路径。