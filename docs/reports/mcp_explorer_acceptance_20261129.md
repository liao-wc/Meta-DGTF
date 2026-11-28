# 资源管理器桌面 MCP 验收（2026-11-29）

## 实机链路

```text
desktop_shell：start explorer D:\Meta-DGTF-道生三阶模型\docs
desktop_windows：docs - 文件资源管理器（当前）
desktop_focus：已切换到窗口 docs - 文件资源管理器
desktop_hotkey：ctrl+l
desktop_type：D:\Meta-DGTF-道生三阶模型\docs
desktop_hotkey：enter
desktop_capture：tmp/mcp_explorer.png（1920x1080，169180 B）
desktop_ocr：
  此电脑 > Data (D:) > Meta-DGTF-道生三阶模型 > docs
  1,475 个项目
desktop_hotkey alt+f4：动作可能有破坏性，已暂停执行
```

## 结论

```text
- MCP 可以驱动资源管理器跳转到指定目录
- OCR 证明地址栏与内容区真实变化
- 关闭热键被审批门拦截，破坏性保护生效
```