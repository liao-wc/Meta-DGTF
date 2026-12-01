# 新目标第22轮：DSH MCP 外部阻塞定性

## 根因

- 安装 @deepseek-ai/dsh-mcp-client@0.0.1-rc.1 被 DSH 拒绝：
  与 dsh 0.2.2-rc.5 不兼容。
- 要求 @deepseek-ai/dsh-{llm,tools,invariants,subprocess} ^0.0.1-rc.1。
- 可用豁免 allow-version + accept-risk，但属于强制不兼容插件，未执行。

## 覆盖口径

- 21 域：passed=20，external_blocked=[dsh_mcp]。
- actionable_total=20，actionable_ratio=1.0。
- coverage_ratio=0.952。
- ok=true（全部可动作域通过 + 明确外部阻塞）。

## 学习快照

- external_blocked=[dsh_mcp]。
- actionable_ratio=1.0。
- learning359 / feedback895 / pending0。

## 结论

- DSH MCP 是插件版本不兼容的外部阻塞，不是 SA 运行时缺陷。
- 未强行安装不兼容插件，避免崩溃/数据损坏风险。