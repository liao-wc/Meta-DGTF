# 任务 DAG 波次规划（#4 深化）

## 新增

- `_task_waves` 拓扑波次：depends_on / deps / blocked_by / after；
- 循环依赖回退为剩余波次，不丢任务；
- EXECUTION_PLAN.md 输出依赖波次；
- TASK_STATE.json 每个任务记录 wave；
- 交付按波次顺序生成。

## 验证

```text
test_task_waves_topological PASS
  T1 → T2(depends T1) → T3(blocked_by T2) = 3 waves
test_autonomous_delivery_v1 PASS
```

## 限制

- 真实远程任务生成仍按波次串行；
- 未支持跨任务并行执行。