# App V2.16.9（2026-11-23）

## UI Automation：按控件名接管任意应用
- ui_tree：读取窗口控件树（名称/类型/坐标/AutomationId）。
- ui_click：按控件名点击按钮/菜单/标签，优先 InvokePattern。
- ui_type：按控件名写入输入框，优先 ValuePattern。
- API：GET /api/desktop/ui_tree?window=...

## 实测
- WinForms 测试窗口：控件树 8 项。
- 输入 HELLO UIA → 点击 Click Me → 输出 clicked:HELLO UIA。
- 审计写入 action_audit。

## 用法
```text
列出 SA UIA Test 的控件
在 SA UIA Test 输入 HELLO UIA
在 SA UIA Test 点击 Click Me
```