# 目标第9轮：CDP UI 实机回归

## 问题

- Selenium Edge WebDriver 在页面加载后执行 JS/点击时驱动层持续崩溃。
- 尝试显式匹配 158 驱动、旧版 158 驱动、独立 profile 均崩溃。

## 解决

- 绕过 WebDriver，直接启动 Edge headless + remote debugging。
- 用 CDP WebSocket 执行 Page.navigate / Runtime.evaluate / Page.captureScreenshot。

## 实测

- 页面标题：Meta-DGTF · 个人工作台
- openSheet('view-agent') 成功
- Agent 面板加载后小SA消息框：49 条
- SA可视化标签：on=true
- 页面无 JS 错误

## 证据

- docs/reports/ui_cdp_smoke.png
- docs/reports/ui_cdp_agent_loaded.png
- docs/reports/ui_cdp_xiaosa.png

## 剩余

- 小SA 标签按钮按 id 的 CDP 点击事件仍需改用 Input.dispatchMouseEvent 验证。
- team/web 外部后端业务实跑。
