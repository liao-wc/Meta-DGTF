# App V2.16.64（2026-11-24）

## 底层点击：消息点击 + 真实鼠标点击
- win32_ops 新增 click_practice：临时 WinForms 双按钮窗口，验证两种点击。
- 控件级：SendMessageW(Button, BM_CLICK) → 标题变为 SA MSG CLICK OK。
- 鼠标级：SetCursorPos + SendInput 左键按下/抬起 → 标题变为 SA MOUSE CLICK OK。
- 6 项检查全部通过；PostMessage WM_CLOSE 关闭测试窗口。
- 新增 POST /api/self/win32 action=click；聊天“底层点击/鼠标点击/控件点击”；Self 能力 win32_click。