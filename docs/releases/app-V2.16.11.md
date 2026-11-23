# App V2.16.11（2026-11-23）

## 视觉闭环 + 前台聚焦修复
- focus_window 在 pygetwindow 触发前台锁报错时，回退 Win32 ShowWindow/SetForegroundWindow。
- vision_locate / vision_click 归一化坐标点击验证通过。

## 实测
- 启动 WinForms 窗口 0.15s。
- 聚焦窗口 0.12s。
- 视觉定位 Click Me 2.06s，框 670,461 149x27。
- 视觉点击 1.77s，实际点击 746,474，程序输出 clicked:。
- 审计链完整。

## 用法
```text
视觉定位 按钮 Click Me
视觉点击 按钮 Click Me
```

## 边界
- 视觉模型可能误定位；优先 UIA 控件名，视觉作为兜底。
- 危险目标词仍会要求批准。