# 互联网外部连接验收（2026-11-29）

脚本：`scripts/internet_acceptance.py`
证据：`docs/reports/internet_acceptance_20261129.json`

## 1. 本机直连 HTTPS

```text
GET https://example.com
→ status 200
```

## 2. App 内 SA → MCP → 外网

```text
POST /api/super_agent/unified/run
task：调用 MCP 工具 sa-desktop.desktop_shell
     命令：curl.exe -s -I https://example.com
→ status done，backend sa_core
→ HTTP/1.1 200 OK
  Server: cloudflare
```

## 3. 外部 MCP 客户端

```text
scripts/mcp_external_client.py
→ handshake ok
→ 9 工具
```

## 总结

```text
direct_https：ok
app_sa_mcp：ok
external_mcp：ok
总 ok：true
```

## 说明

互联网连接不是靠 App 自身直连冒充 SA，而是：
App 内 SA → 原生 mcp_call → 桌面 MCP → 系统 shell → 外网。