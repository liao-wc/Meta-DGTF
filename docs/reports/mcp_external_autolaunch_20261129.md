# 外部 MCP 无 Edge 自愈验证（Round 53，2026-11-29）

## 场景
```text
1. taskkill 全部 msedge.exe；
2. 外部独立 MCP 客户端调用 sa_browser_goto；
3. 不预先打开任何浏览器。
```

## 结果
```text
ok：true
goto_ok：true
opened_by：tabs_new
title：Example Domain
url：https://example.com/
page_ok：true
```

## 意义
```text
自愈发生在 SA MCP Server 边界内，
不是某个测试脚本特权；
任何 MCP 客户端调用都可用。
```