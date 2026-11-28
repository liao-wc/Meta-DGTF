# 同轮混合成本 A/B（2026-11-28）

同一任务、同一 App 会话、两个 goal：

```text
任务：帮我读取 tmp/hybrid_local.txt 并说明内容
```

## A：prefer_cloud

```text
status：done，attempts：1
planner_arm：cloud
arms：engine,local,cloud,deterministic
elapsed_ms：1738
tokens：1036
budget.cloud_blocked：空
```

## B：prefer_cheap

```text
status：done，attempts：1
planner_arm：local
arms：engine,local,deterministic
elapsed_ms：33451
tokens：6605（本地 token 计数）
budget.cloud_blocked：prefer_cheap
estimate.cloud_avg_tokens：686（已吸收 A 的真实用量）
```

## 结论

```text
A：约 1.7s，1036 cloud tokens
B：约 33.5s，0 cloud tokens；本地 token 6605
两者均 done
```

同轮 A/B 证明 per-goal 成本策略真实影响 planner 选臂。