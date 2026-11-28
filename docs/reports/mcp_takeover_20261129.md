# MCP 接管应用 + 外网实机验收（2026-11-29）

## 1. App MCP 端点

```text
GET/POST /api/agent/mcp/test
配置：configs/mcp_sa.json
servers：sa-meta-dgtf
tools：27（23 SA + 4 资源/提示）
ok：true
```

## 2. 新增桌面 MCP Server

`dgtf_super_agent/src/sa_desktop_mcp.py`

```text
desktop_windows     列出本机窗口
desktop_focus       聚焦窗口
desktop_click       鼠标点击
desktop_type        键盘输入
desktop_capture     截屏
desktop_ocr         OCR
desktop_app_launch  启动应用
desktop_shell       运行命令
```

配置：`configs/mcp_desktop.json`

## 3. App 端点加载桌面 MCP

```text
配置：configs/mcp_desktop.json
servers：sa-desktop
tools：12（8 桌面 + 4 资源/提示）
ok：true
```

## 4. 实机调用（MCP 客户端）

```text
desktop_windows → 真实窗口列表：
  app后端设计 — DeepSeek Harness（当前）
  Nahimic
  Windows 输入体验
  Program Manager

desktop_capture → 截屏保存：
  dgtf_memory/desktop/shot_20261129_002431.png
  1920x1080，797034 bytes

desktop_shell → curl.exe https://example.com
  HTTP 200
```

## 5. 修复

```text
build_external_tools 只取 command，忽略 args
→ python 进入 REPL 等待，MCP 启动挂起
修复：新增 command_of(command + args)，
inventory/build_external_tools/MCPManager 全部使用。
```

## 6. 测试

```text
test_mcp_command：3 passed
test_mcp_desktop：1 passed（真实窗口）
```