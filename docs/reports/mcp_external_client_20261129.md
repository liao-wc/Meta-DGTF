# 外部 MCP 客户端 + 互联网连接验收（2026-11-29）

## 1. 独立外部客户端

`scripts/mcp_external_client.py`（不 import 任何 SA 代码）

```text
initialize：protocol 2024-11-05
server：meta-dgtf-desktop 0.1.0
tools：9
desktop_windows：真实窗口列表
```

窗口读数：

```text
- app后端设计 — DeepSeek Harness [1003,166,534,607]（当前）
- Nahimic [0,39,1536,784]
- Nahimic [-7,-7,1550,830]
- Windows 输入体验 [0,0,1536,864]
- Program Manager [0,0,1536,864]
```

## 2. App MCP 端点

```text
configs/mcp_desktop.json → 13 工具
configs/mcp_sa.json → 27 工具
```

## 3. 互联网外部连接

```text
MCP desktop_shell：
  curl.exe -s -o NUL -w "%{http_code}" https://example.com
→ HTTP 200
```

## 4. 结论

```text
外部 MCP 客户端可完整握手并调用桌面工具；
桌面工具可访问互联网；
App 端点可加载 SA/桌面两类 MCP Server。
```