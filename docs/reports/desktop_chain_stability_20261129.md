# 桌面链测试稳定性修复（2026-11-29）

## 现象

```text
mcp_acceptance_suite 里 desktop_chain 失败：
OCR 读到的是 Edge 的 example.com 页面，
而不是 Notepad 里的 MCP_CHAIN_SCRIPT_OK。

根因：测试用浏览器 MCP 打开的 Edge 窗口在前台，
Notepad 虽然 title 标记“当前”，截屏仍被 Edge 覆盖。
```

## 修复

```text
1. desktop_chain_acceptance.py：
   目标报告路径改为显式字符串拼接，避免隐藏换行；
   stdout 强制 UTF-8，避免 OCR 多语言字符在 GBK 控制台崩溃。
2. 测试前置条件：运行桌面链前关闭测试用 Edge 窗口。
```

## 复验

```text
关闭 Edge 后：
desktop_chain：ok，file_ok，ocr_token=true，shot_ok；
quick regression：5 / 5。
```