# App 2.10.1（2026-11-10，PATCH · 连接保持）

## 主题

Super-Agent 首次发送后保持连接，直到再次点击按钮。

## 改动

- 不再在发送时 setDgtfAgentMode(false)
- 首屏按钮持续 on
- E2E mode_persistent
## 验证

- App/全检/UI E2E
