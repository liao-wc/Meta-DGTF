# SA 自主调用自身 MCP 文件工具（2026-11-29）

## 目标

```text
帮我调用 MCP 工具 sa-meta-dgtf.sa_file_read 参数
  {"path":"docs/reports/SA_FINAL_ACCEPTANCE_20261129.md","max_chars":300}
```

## 结果

```text
status：done，attempts 1
planner_arm：mcp
DNT：substantive（MCP 证据）

输出：
  mcp__sa-meta-dgtf__sa_file_read 调用成功
  chars=3791，truncated=true
  文本开头：# Meta-DGTF / SA 实机验收总文档
```

## 期间修复的真实缺陷

```text
action_governor 的 mcp_call 默认只加载 configs/mcp_desktop.json，
LLM 规划还会显式传 config=desktop，导致 SA 自身 MCP 工具不可见。

修复：mcp_call 始终合并加载 mcp_desktop.json + mcp_sa.json，
显式 config 也再补齐两个默认配置。
```

## 测试

test_fast_plan_self_mcp PASS；action_governor tests 11 passed。

## 意义
```text
SA 不只是被外部客户端调用：
它能在自主循环里调用自己的 MCP 工具读取自己的证据文档，
形成“自我观察”的闭环。
```