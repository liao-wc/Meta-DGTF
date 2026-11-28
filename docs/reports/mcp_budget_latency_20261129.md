# MCP 滑窗延迟进入预算（2026-11-29）

## 新增

```text
loop action.hybrid_costs.mcp_avg_ms
  ← recent/decay planner_arms.mcp.avg_ms
hybrid estimate.mcp_avg_ms / mcp_est_ms
```

## 真实目标读数

```text
goal：帮我调用 MCP 工具 sa-desktop.desktop_windows
status：done，attempts：1
mode：mcp_first
first_arm：mcp
planner_arm：mcp
budget.estimate.mcp_avg_ms：755
budget.estimate.mcp_est_ms：755
```

## 意义

```text
MCP 臂的真实延迟（滑窗）现在进入预算估算，
与 cloud_avg_ms / est_latency_ms 同表，
auto 选路可以用最近实际 MCP 耗时而不是固定常数。
```

## 测试

test_mcp_cost_in_budget_estimate PASS；hybrid tests 19 passed