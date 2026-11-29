# App 2.16.151 SA 现场可见性（2026-11-29）

## UI 实测
```text
App 2.16.151，真实无头 Edge 读取概览：
  SA 现场可见：前台 app后端设计 — DeepSeek Harness · DeepSeek Harness.exe
  可见窗口：DeepSeek Harness | Nahimic | Nahimic | Windows 输入体验 | Program Manager
  最近工具：shell:ok · desktop_run:ok · mcp_call:ok · file_write:ok
  contains_activity=true
```

## 接口
```text
/api/sa/activity：前台窗口/进程/pid/rect、光标、可见窗口前 10、最近工具
/api/health.activity：同一快照，TTL 3s
```

## 新增工具动作
```text
desktop_window action=show：
  还原 + SetForegroundWindow + BringWindowToTop
  返回 verified；实测 title=DeepSeek Harness，valid=true，minimized/visible 状态正确
```

## 意义
```text
SA 迭代打开的浏览器/窗口/工具不再“隐身”；
用户在同一页看到前台是谁、有哪些窗口、最近执行了什么；
SA 也随时能 show 指定窗口。
```