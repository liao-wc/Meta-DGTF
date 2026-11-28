# App × MCP × 互联网 综合实机验收（2026-11-29）

目标：通过 APP 让 SA 接管本地电脑、通过 MCP 接管应用、通过互联网与外部连接。

## 一、APP 内 SA 对话

```text
POST /api/super_agent/unified/run
native_control=true，permission=danger-full-access

任务：调用 MCP 工具 sa-desktop.desktop_windows
结果：done，backend=sa_core
真实窗口：
  app后端设计 — DeepSeek Harness（当前）
  Nahimic
  Windows 输入体验
  Program Manager
```

## 二、MCP 接管桌面应用

```text
桌面 MCP 工具（13 含资源/提示）：
  desktop_windows / focus / click / type
  desktop_hotkey / capture / ocr / app_launch / shell

完整链路：
  聚焦 *sa_desktop_blank.txt - Notepad
  点击 (785,469)
  输入 MCP_MOUSE_KB_OK_20261129
  ctrl+a / ctrl+c
  Get-Clipboard → MCP_MOUSE_KB_OK_20261129
  截屏 dgtf_memory/desktop/shot_20261129_002730.png（405856 B）
  taskkill Notepad PID 3948
```

## 三、MCP 端点与外部客户端

```text
App /api/agent/mcp/test：
  configs/mcp_sa.json → 27 工具
  configs/mcp_desktop.json → 13 工具

独立外部客户端 scripts/mcp_external_client.py：
  protocol 2024-11-05
  server meta-dgtf-desktop
  9 工具 + 真实窗口调用
```

## 四、互联网外部连接

```text
App 内 SA → MCP desktop_shell → 外网：
  curl.exe -s -I https://example.com
  → HTTP/1.1 200 OK
  Server: cloudflare
```

## 五、成本与 DNT

```text
MCP 证据纳入 DNT substantive / L5
App 内调用走 sa_core，不伪造自主性
混合成本策略仍在独立循环中生效
```

## 六、证据文件

```text
docs/reports/mcp_takeover_20261129.md
docs/reports/mcp_desktop_acceptance_20261129.md
docs/reports/mcp_external_client_20261129.md
docs/reports/app_sa_mcp_conversation_20261129.md
当前文档
```

## 七、结论

```text
APP 内 SA 已能：
1. 通过 mcp_call 调用桌面 MCP 接管本机应用
2. 通过 MCP 外部客户端被其他程序接入
3. 通过 MCP 工具访问互联网（HTTP 200）
```