# MCP 模式 × 成本策略 A/B（2026-11-29）

同一任务：帮我调用 MCP 工具 sa-desktop.desktop_windows

## normal

```text
status：done，attempts 1
mode：mcp_first
first：mcp
arms：mcp, deterministic, engine, local, cloud
budget.cloud_blocked：空
elapsed_ms：708
```

## cheap

```text
status：done，attempts 1
mode：mcp_first
first：mcp
arms：mcp, deterministic, engine, local
budget.cloud_blocked：prefer_cheap
elapsed_ms：488
```

## 结论

```text
cheap 模式保留 MCP 首臂，只裁掉 cloud；
MCP 本地 0 token 成本不受预算阻碍，
两条路径都 done，cheap 反而更快。
```