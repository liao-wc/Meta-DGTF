# 云端滑窗成本进入预算（Round 20，2026-11-29）

## 目标

读取 docs/reports/SA_FINAL_ACCEPTANCE_20261129.md 并总结三条主线

## 结果

```text
status：done
attempts：1
planner_arm：cloud
planner_model：deepseek-chat
mode：engine_first
resolved_policy：balanced
```

## budget.estimate

```text
est_tokens：1441
cloud_avg_tokens：1181
est_latency_ms：65276
mcp_avg_ms：1321
mcp_est_ms：1321
chars：812
```

## 意义
```text
云端臂的滑窗真实成本（1181 tokens）和 MCP 滑窗延迟（1321ms）
进入预算估算，不再使用固定默认常数；
auto/balanced 也能基于最近成本做判断。
```