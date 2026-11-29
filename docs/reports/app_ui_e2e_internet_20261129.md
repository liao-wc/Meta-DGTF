# APP UI 端到端 SA + MCP + 互联网（2026-11-29）

## 路径

```text
真实无头 Edge 打开 App（带 token）
→ 注入 permission=danger-full-access
→ 设置 #question：调用 MCP 工具 sa-desktop.desktop_shell
   curl.exe -I https://example.com
→ UI 的 startUnifiedSaHome(task)
→ App /api/super_agent/unified/run
→ SA 原生 mcp_call
→ 返回 HTTP/1.1 200 OK
```

## 结果

```text
ok：true
final：
已执行 mcp_call：
MCP 调用 mcp__sa-desktop__desktop_shell
HTTP/1.1 200 OK
Server: cloudflare
cf-cache-status: HIT
```

## 说明

```text
shell 类 mcp_call 在 workspace-write 权限下会被 policy 拒绝；
UI 测试显式注入 danger-full-access，
与用户当前授予的全权限一致。
```

## 证据

scripts/app_ui_sa_run_check.py
docs/reports/app_ui_sa_run_check_20261129.json
docs/reports/app_ui_sa_run_20261129.png