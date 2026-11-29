# MCP 只读权限分类修复（2026-11-29）

## 问题

```text
App UI 默认 workspace-write 时，
连只读 MCP 工具（desktop_windows）也被拒绝：
“权限不足：mcp_call 动作需要全权限”。
```

## 根因

```text
1. classify 把所有 mcp_call 默认归为 write；
2. 权限分支只放行 file_read/search，
   未放行 risk=read。
```

## 修复

```text
1. classify mcp_call：
   desktop_windows/capture/ocr、sa_file_read、sa_browser_page 等 → read
   desktop_shell → execute（破坏命令 → destructive）
   browser click/type/new/close → interactive
   file_write → write
2. 权限分支：risk=read 直接放行。
```

## 验证

```text
workspace-write + desktop_windows：
  status=done，MCP 返回窗口列表
workspace-write + desktop_shell curl：
  仍 policy_denied（execute 需全权限）
action_governor tests：13 passed
```