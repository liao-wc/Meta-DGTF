# 成本选路三档策略（2026-11-28）

## 策略

```text
DGTF_HYBRID_COST_POLICY=balanced（默认）
DGTF_HYBRID_COST_POLICY=cheap    → cloud 排除
DGTF_HYBRID_COST_POLICY=speed    → planner 自动 prefer cloud
```

## speed 真实目标

```text
目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done
attempts：1
planner_arm：cloud
cost_policy：speed
arms：engine,local,cloud,deterministic
elapsed_ms：2104
tokens：1233
```

## 说明

本次没有 per-goal 标志，速度策略自动选 cloud；
cheap 模式则自动排除 cloud。