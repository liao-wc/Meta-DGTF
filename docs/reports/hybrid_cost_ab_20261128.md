# 混合成本选路 A/B 对照（2026-11-28）

同一类任务：帮我读取 tmp/hybrid_local.txt 并说明内容

## A：cloud 允许

```text
目标：验证云端token
status：done，attempts：1
planner_arm：cloud
planner_model：deepseek-chat
elapsed_ms：1558
tokens：1021（prompt 973 / completion 48 / cache hit 768）
hybrid_mode：engine_first
```

## B：省钱模式（cloud 排除）

```text
目标：验证省钱模式
status：done，attempts：1
arms：engine, local, deterministic
budget.cloud_blocked：prefer_cheap
planner_arm：local
elapsed_ms：25180
tokens：0
hybrid_mode：engine_first
```

## 对照结论

```text
A：约 1.6 秒，1021 tokens
B：约 25.2 秒，0 tokens
两者都 done
```

成本感知选路有效：省钱模式确实避开云端费用，但本地规划延迟明显更高。
后续可按预算/延迟目标自动选择。