# App V2.16.62（2026-11-24）

## Win32 SendMessage 控件级操作
- win32_ops 新增 EnumChildWindows / SendMessageW / PostMessageW：直接给原生 Edit 控件发 WM_SETTEXT、WM_GETTEXT、WM_CLOSE。
- 实测：临时 WinForms 窗口 → 枚举子控件（WindowsForms10.EDIT）→ SendMessage 写入 → WM_GETTEXT 回读 “SA SENDMESSAGE 2026” → WM_CLOSE。
- 5 项检查全部通过；不依赖鼠标键盘模拟，属于底层窗口消息操作。
- 新增 POST /api/self/win32 action=control/message；聊天“发窗口消息/SendMessage”；Self 能力 win32_messages。

## 边界
- 测试窗口临时创建、强制清理；不改用户应用。