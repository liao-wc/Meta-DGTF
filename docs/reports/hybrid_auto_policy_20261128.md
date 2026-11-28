# 成本策略 auto 解析（2026-11-28）

## 解析规则

```text
auto + token 目标 → 若 est_tokens > max_tokens：cheap
auto + 延迟目标 → 若 cloud_avg_ms ≤ max_latency_ms：speed
否则 balanced
```

## 真实 App 目标

```text
env：DGTF_HYBRID_COST_POLICY=auto
     DGTF_HYBRID_MAX_LATENCY_MS=5000

目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done，attempts：1
planner_arm：cloud
cost_policy：auto
resolved_policy：speed
auto_reason：latency_target_needs_cloud
arms：engine,local,cloud,deterministic
elapsed_ms：2022
tokens：1020
```

## 意义

无需 per-goal 标志，按延迟/token 目标自动解析成本策略并选臂。