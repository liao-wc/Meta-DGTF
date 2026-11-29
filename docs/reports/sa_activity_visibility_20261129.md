# SA 现场可见性（2026-11-29）

## 需求
SA 迭代过程中打开的浏览器、窗口、UIA/工具要能被用户看到，不能隐身。

## 实现
```text
App 2.16.151：
  /api/sa/activity
  /api/health.activity
  概览新增：
    SA 现场可见：前台 title · process
    可见窗口：前 5 个标题
    最近工具：tool:ok · ...

desktop_window action=show：
  SW_RESTORE + SetForegroundWindow + BringWindowToTop
  返回 verified
```

## 实测
```text
前台：app后端设计 — DeepSeek Harness（DeepSeek Harness.exe）
可见窗口：DeepSeek Harness | Nahimic | Nahimic | Windows 输入体验 | Program Manager
最近工具：shell:ok · desktop_run:ok · mcp_call:ok · file_write:ok
contains_activity=true
```

## 桌面链稳定化
```text
测试前清理残留 Notepad；
查找窗口改为 4 次重试；
连续 2 次 desktop_chain ok=true（无 OCR，走 UIA/context）。
```