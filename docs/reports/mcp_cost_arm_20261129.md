# 混合成本 × MCP 选路（2026-11-29）

## 新增

```text
fast_plan 命中 mcp_call 时 planner_arm=mcp
memory planner_arms 统计 mcp 运行/耗时/token
```

## 真实目标读数

```text
goal：帮我调用 MCP 工具 sa-desktop.desktop_windows
status：done，attempts：1
planner_arm：mcp
hybrid：engine_first
substantive：true
```

## planner_arms

```text
mcp：runs 1，done 1，tokens 0，avg_ms 705.0
deterministic：runs 329，done 304，avg_ms 8158.4
local：runs 6，done 6，tokens 26615，avg_ms 33745.0
cloud：runs 7，done 7，tokens 6504，avg_ms 1690.4
```

## 意义

```text
MCP 现在是可计量的一条执行臂：0 token、低延迟、成功率可统计，
混合成本决策可以把它与 deterministic/local/cloud 放在同一张表里比较。
```