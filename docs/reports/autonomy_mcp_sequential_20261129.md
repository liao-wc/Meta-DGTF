# 自主循环连续 MCP 目标（2026-11-29）

## 结果

```text
5 / 5 done
attempts：1（每个）
hybrid：engine_first
dnt.substantive：true
layer_runtime coverage：1.0
```

## 任务与证据

```text
1 windows → 真实窗口列表
2 shell echo MCP_SEQ_2 → MCP_SEQ_2
3 shell echo MCP_SEQ_3 → MCP_SEQ_3
4 windows → 真实窗口列表
5 shell echo MCP_SEQ_5 → MCP_SEQ_5
```

## 修复的两个真实问题

```text
1. mcp_call 内层工具失败仍被当成成功
   → 现在按内层 ok 返回失败
2. MCP 证据 ok=false 仍算 substantive
   → DNT 现在忽略 ok=false 的 mcp 证据
```

## 脚本/证据

`scripts/autonomy_mcp_sequential.py`
`docs/reports/autonomy_mcp_sequential_20261129.json`