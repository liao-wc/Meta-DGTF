# App V2.16.8（2026-11-23）

## 桌面接管 MVP
- 截屏、屏幕 OCR。
- 窗口列表、切换窗口、关闭窗口（需批准）。
- 鼠标移动/点击（左/右/双击）。
- 键盘输入（中文走剪贴板）、快捷键（Alt+F4 等需批准）。
- 启动应用。
- 所有动作经 action_governor 审计；交互动作要求完全权限。

## API
- GET /api/desktop/windows
- GET /api/desktop/screenshot

## 实测
- 启动测试窗口 → 切换 → 点击 → 输入「SA DESKTOP 中文 123」→ 截屏 → 关闭（批准）→ 文本落盘成功。
- 截屏 1920x1080；OCR 3.0s。
- 证据：docs/reports/desktop_takeover_20261123.json

## 边界
- 仍不是远程桌面；App 关闭后无控制端。
- 危险点击/快捷键无法预知全部后果，关键动作保留批准；鼠标移到左上角可紧急中断。
# App 2.16.8 desktop E2E

- 启动测试窗口 0.19s
- 切换窗口 0.18s
- 点击 450,300 0.51s
- 输入中文文字 0.38s
- 截屏 0.34s
- 关闭窗口 approval_required -> 批准 0.19s
- 落盘 SA APP DESKTOP 中文 123
- 审计链 126 rows broken=[]
