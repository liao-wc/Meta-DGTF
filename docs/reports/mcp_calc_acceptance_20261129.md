# 计算器桌面 MCP 验收（2026-11-29）

## 新工具

```text
desktop_close  关闭窗口（受审批门保护）
```

## 实机链路

```text
desktop_shell：start calc
desktop_windows：计算器 [80,0,1038,808]（当前）
desktop_focus：已切换到窗口 计算器
desktop_click：(180,150) left×1
desktop_type：123+456
desktop_hotkey：enter
desktop_capture：tmp/mcp_calc.png（1920x1080，333288 B）
desktop_ocr：【第 1 页】计算器 … 123 + 456 = 579
desktop_close：动作可能有破坏性，已暂停执行，等待批准
```

## 结论

```text
- 鼠标/键盘真的改变了计算器状态（OCR 读到 579）
- 截屏与 OCR 形成眼睛闭环
- 关闭动作被审批门拦截，说明破坏性保护生效
```

## App 端点

```text
configs/mcp_desktop.json → 14 工具
```