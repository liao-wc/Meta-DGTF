# MCP 自动预算决策（2026-11-29）

## 规则

```text
auto + MCP 任务 + mcp 可用
→ resolved_policy = mcp_local
→ auto_reason = mcp_local_fast
→ mode = mcp_first，first_arm = mcp
```

## 真实 App 目标

```text
env：DGTF_HYBRID_COST_POLICY=auto
goal：帮我调用 MCP 工具 sa-desktop.desktop_windows
status：done，attempts：1
mode：mcp_first
first_arm：mcp
cost_policy：auto
resolved_policy：mcp_local
auto_reason：mcp_local_fast
planner_arm：mcp
substantive：true
```

## 测试

test_auto_policy_mcp_task PASS；hybrid tests 18 passed