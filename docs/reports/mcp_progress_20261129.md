# MCP 接管链路进展（2026-11-29）

## 已验证

```text
MCPClient 直连 sa_mcp_server：
  tools：23
  sa_status：ok

工具：sa_status / sa_remember / sa_memory_search /
      sa_browser_* / sa_self_cycle / sa_journal / ...
```

## 修复

```text
build_external_tools 把命令字符串传给 MCPClient，
MCPClient 却按字符拆成列表，导致 CreateProcess FileNotFoundError。
→ 兼容字符串命令，转 [command]。
```

## 新增配置

`configs/mcp_sa.json`（servers.sa-meta-dgtf，stdio）

## 未完成

App `/api/agent/mcp/test` 路径在 App 进程内出现挂起，
回滚该半成品改动；下一轮继续定位并完成 App 侧 MCP 验收。