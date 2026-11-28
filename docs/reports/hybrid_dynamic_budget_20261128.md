# 动态预算估算（2026-11-28）

## 数据链路

```text
memory.stats().planner_arms.cloud.tokens / runs
→ loop action.hybrid_costs.cloud_avg_tokens
→ runner ctx.hybrid_costs
→ hybrid_strategy.estimate.costs
→ budget.estimate
```

## 真实目标读数

```text
目标：运行命令：echo HYBRID_GOAL_OK
status：done，attempts：1
estimate.est_tokens：1899
estimate.cloud_avg_tokens：510
estimate.est_latency_ms：1600
chars：1499
```

## 说明

cloud_avg_tokens=510 来自历史真实用量（1021 tokens / 2 runs），
不再是固定常数 1021；预算估算随历史成本自适应。