# AGI 生态闭环 · 第 47 轮：长任务检查点/断点续跑

## 1) checkpoint

- agent_loop task_id；
- 每步保存 messages/obs/step/status；
- dgtf_memory/agent_tasks/<id>.json；
- 失败/完成状态落盘。

## 2) resume

- resume_task(task_id)；
- 从 running checkpoint 继续；
- 本地任务：长任务/长任务状态/恢复长任务。

## 3) API

```text
/api/agent/loop/task?q=...
/api/agent/loop/task_status?id=...
```

## 实测

```text
TASK True 93177fe56d3c 1 step
当前 App 版本 2.16.424，余额 9.0，pending 0
```

## 状态

```text
APP 2.16.424
warnings=[]
pending=0
余额 ¥9.00
```

## 测试

```text
31 passed
```