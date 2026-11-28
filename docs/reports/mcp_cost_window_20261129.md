# MCP 成本臂滑窗统计（2026-11-29）

## 连续目标

```text
5 / 5 done，attempts 1
substantive：true
layers：1.0
```

## recent_planner_arms.mcp

```text
runs：6
done：6
tokens：0
avg_ms：929.2
```

## decay_planner_arms.mcp（decay0.9）

```text
runs：6
done：6
weight：4.1474
avg_tokens：0
avg_ms：974.2
```

## 结论

```text
MCP 执行臂已完整进入 recent(100) 与 decay(0.9) 成本统计；
0 token、约 0.93–0.97 秒，可直接与 deterministic/local/cloud 比较。
```