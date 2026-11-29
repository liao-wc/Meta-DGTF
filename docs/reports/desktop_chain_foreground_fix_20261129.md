# 桌面链抗前台浏览器遮挡（2026-11-29）

## 问题

```text
浏览器 MCP 打开的 Edge 在前台时，
desktop focus API 无法把 Notepad 提到前台，
点击 Notepad 标题坐标又落在覆盖的 Edge 上，
导致 OCR 读到 Edge 页面而不是 MCP_CHAIN_SCRIPT_OK。
```

## 修复

```text
desktop_chain_acceptance.py 测试前置：
用 ctypes EnumWindows 枚举可见窗口，
把标题含 edge/http/example.com 的浏览器窗口最小化
（只最小化，不关闭），再聚焦 Notepad。
```

## 复验

```text
Edge 窗口保持打开时：
desktop_chain：ok，file_ok，ocr_token=true
window：...（当前）
quick regression：5 / 5
```