# 浏览器桌面 MCP 接管（2026-11-29）

## 实例

独立 Edge 配置目录 `tmp/edge_mcp_profile`，不影响用户已有窗口。

## 链路

```text
1. desktop_shell：Start-Process msedge --new-window
   --user-data-dir=<repo>/tmp/edge_mcp_profile
   https://example.com
2. desktop_windows：
   Example Domain - 个人 - Microsoft Edge [-7,-7,1550,830]
3. desktop_focus：已切换到窗口 Example Domain - 个人 - Microsoft Edge
4. desktop_capture：mcp_edge.png（1920x1080，413093 B）
5. desktop_ocr：读取到 Edge 欢迎页 / 翻译提示 / 标题栏 Example Domain
6. desktop_hotkey ctrl+l → desktop_type https://httpbin.org/get → enter
7. 再截屏 + OCR：标题变为 httpbin.org/get - 个人 - Microsoft Edge
```

## 证据

docs/reports/mcp_edge_20261129.png
docs/reports/mcp_edge_httpbin_20261129.png

## 说明

Edge 首次启动欢迎层遮住页面正文，OCR 主要读到浏览器 UI 与标题；
但地址栏导航后窗口标题从 Example Domain 变成 httpbin.org/get，
证明 MCP 键盘/鼠标确实驱动了浏览器。

## 清理

仅结束 commandline 含 edge_mcp_profile 的测试 Edge 进程；
用户已有 Edge 窗口未受影响。