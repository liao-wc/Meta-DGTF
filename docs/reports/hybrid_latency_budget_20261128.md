# 延迟预算自适应（2026-11-28）

## 新增

```text
memory planner_arms.{arm}.total_ms
memory planner_arms.{arm}.avg_ms
loop action.hybrid_costs.cloud_avg_ms
hybrid estimate.est_latency_ms 使用历史平均
```

## 真实目标读数

```text
目标：运行命令：echo HYBRID_GOAL_OK
status：done，attempts：1
budget.estimate.cloud_avg_tokens：510
budget.estimate.est_latency_ms：1618
chars：1489
```

## 说明

est_latency_ms=1618 来自历史 cloud 目标真实执行耗时（约1558/1679ms），
不再是固定 1600；token 与延迟都随历史成本自适应。