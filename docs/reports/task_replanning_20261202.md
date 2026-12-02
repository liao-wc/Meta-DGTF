# 多轮任务规划与状态（#4 深化）

## 新增

- 任务级 replan 轮次 2–3：质量门失败后按任务重规划；
- 每个任务记录 attempts / rounds / status / files；
- `TASK_STATE.json` 写入 round 结果与 replan 原因；
- `EXECUTION_PLAN.md` 记录任务顺序与验收；
- 单测覆盖 quality 连续失败 → replan → PASS。

## 验证

```text
test_autonomous_delivery_task_replan PASS
test_autonomous_delivery_v1 PASS
TASK_STATE round>=2, replan_T* stage 存在
```

## 限制

- replan 是无依赖图的顺序任务重试，不是完整 planner；
- 任务依赖目前按 TASKS 顺序，未自动拓扑排序。