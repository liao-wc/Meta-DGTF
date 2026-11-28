# App V2.16.61（2026-11-24）

## 底层 Win32 操作能力
- 新增 win32_ops.py：ctypes 直接调用 user32，EnumWindows / GetWindowText / SetForegroundWindow / SendInput / SetCursorPos。
- 实测通过：枚举窗口、原生查找测试窗口、设置前台、Unicode 键盘发送、剪贴板回读、鼠标坐标设置与验证。
- 回读文本：SA WIN32 2026。
- 接入 self_tooling（win32_native 检查，限频 30 分钟）、GET/POST /api/self/win32、聊天“底层代码操作窗口/用 win32”、Self 能力 win32_native。

## 边界
- 测试窗口为临时 Tk 进程，完成后关闭；剪贴板恢复；不操作系统关键窗口。