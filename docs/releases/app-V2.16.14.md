# App V2.16.14（2026-11-23）

## 多策略点击
- click_target：先 UIA 按控件名，失败再视觉定位点击。
- 实测：Click Me → method=uia；白色的 Click Me 按钮 → method=vision；均触发按钮。

## 浏览器持久化配置
- Edge 使用 dgtf_memory/browser_profile。
- 实测 localStorage 重开浏览器后仍保留。登录态可跨会话复用（取决于站点）。

## 用法
```text
在 SA UIA Test 智能点击 Click Me
在 SA UIA Test 智能点击 白色的 Click Me 按钮
```
## App 实机端到端
- 智能点击 Click Me：1.75s，method=uia。
- 智能点击 白色的 Click Me 按钮：2.82s，method=vision。
- 两次均触发按钮输出 clicked:。
