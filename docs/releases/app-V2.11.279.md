# App V2.11.279 发布说明

日期：2026-11-16
主题：WorkBuddy 登录后自动生效

## 问题

2.11.278 只在 App 启动时探测一次登录态。但登录是用户**事后**双击
`login_workbuddy.cmd` 完成的人工动作，App 无从得知——必须重启才认。

## 修法

- 启动预热线程改为常驻：每 **5 分钟**强制重探一次，登录成功后
  `workbuddy_chat` / `workbuddy_tools` 自动进入调度候选，无需重启；
- 新增 `GET /api/agent/backends/refresh`：界面点「刷新后端」立即重探；
- 配置面板状态行加刷新按钮，前端每 60 秒自动刷新显示。

探测仍是一次最小 CLI 调用（约 12s），在后台线程完成，不阻塞界面和调度；
调度层的 `plan()` 只读缓存，不同步等待。

## 使用顺序

1. 双击项目根 `login_workbuddy.cmd`
2. 在 TUI 里输入 `/login` 完成授权，然后 `/exit`
3. App 会在 5 分钟内自动识别；不想等就点配置面板的「刷新后端」

## 补充

- 手动「刷新后端」在后台探测中时会**等待其结束**再返回，不再"点了没反应"；
- 首屏输入框删掉 DSH Agent 模式按钮，只保留 Super Agent。内部路径仍可切到 DSH
  （历史会话恢复等），不影响 DSH 守护与 API。

## 判据

SA 套件 209/209；`fast_gate` 32/0；`node --check` 通过。
实机点击验收：浏览器输入框 → Super Agent 发送 → `deepseek_web` → timeline 4 条 → `done`。
