# Meta-DGTF App V2.16.262

## 任务取消状态收敛

- cancel_task 杀进程后启动看门狗（6s）。
- _run 未收尾则强制 status=cancelled、ended_at，并归档。
- _finalize 防重复取消归档。
- 修复 cancelled=true 但 status 永远 running、retry 409 的问题。
