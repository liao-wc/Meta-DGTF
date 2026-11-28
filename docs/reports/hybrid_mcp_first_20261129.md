# MCP 独立混合模式（2026-11-29）

## 新增

```text
hybrid_strategy：任务命中 MCP 语义时
  mode = mcp_first
  arms = mcp, deterministic, engine, local, cloud
  first_arm = mcp
```

## 真实目标读数

```text
goal：帮我调用 MCP 工具 sa-desktop.desktop_windows
status：done，attempts：1
mode：mcp_first
first_arm：mcp
planner_arm：mcp
arms：mcp, deterministic, engine, local, cloud
substantive：true
```

## 成本读数

```text
hybrid_modes.mcp_first：runs 1，done 1，avg_ms 875.0
planner_arms.mcp：0 tokens，约 0.9s
```

## 意义

```text
MCP 不再只是执行工具，而是混合系统的一条独立选路模式；
成本/延迟/成功率可与 deterministic/local/cloud 同表比较。
```