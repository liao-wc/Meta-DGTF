# App 2.6.0（2026-11-10，MINOR · 远程 API 默认关闭）

## 主题

Super-Agent 默认零远程 API 费用。

## 改动

- remote_api_enabled 默认 False
- 关闭时复杂任务也走本地
- 面板新增「允许远程 API」开关
- V2成本显示远程开关状态

## 验证

- 配置默认 False
- 复杂任务路由 local_complex
- App 测试/全检/UI E2E
