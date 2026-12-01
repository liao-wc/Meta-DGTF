# DSH MCP 重启批准记录

## 批准

- 用户已批准高风险管理门 1：重启 DSH，加载 sa_* MCP 工具。
- 时间：2026-12-01 12:54（Asia/Shanghai）。

## 配置确认

- DSH profile：C:/Users/18432/.dsh/profiles/desktop/cordis.patch.yml
- 活动条目：mcp-sa
- serverName: sa
- command: python.exe
- args 指向 dgtf_super_agent.src.sa_mcp_server
- 重启后应加载 sa_* MCP 工具，无需额外改配置。

## 未自动执行原因

- DSH GUI 正在运行。
- App /api/dsh/restart 的安全闸明确拒绝重启运行中的 DSH：
  “DSH 已在运行，请用「重新发现」；要重启请先手动关掉 DSH 窗口”。
- 从当前会话内部强杀 DSH 会直接中断本轮/本会话，属于不可接受的自中断。

## 用户操作

- 手动关闭 DeepSeek Harness 窗口。
- 重新打开 DSH。
- 重启后检查 sa_* MCP 工具进入工具列表。

## 新目标

- goal-de0bc95f-3e92-4fc1-ba04-4eab65968523
- active，256轮上限。