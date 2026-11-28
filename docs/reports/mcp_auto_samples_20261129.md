# auto + MCP 连续样本（2026-11-29）

## 结果

```text
3 / 3 done，attempts 1
mode：mcp_first
first_arm：mcp
cost_policy：auto
resolved_policy：mcp_local
auto_reason：mcp_local_fast
planner_arm：mcp
```

## 延迟

```text
样本 1：735ms
样本 2：563ms
样本 3：606ms
```

## 结论

```text
auto 策略对 MCP 任务稳定解析为 mcp_local，
无需云端，0 token，约 0.56–0.74s。
```