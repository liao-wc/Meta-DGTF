# App V2.11.217 发布说明

日期：2026-11-14
主题：App 高优先级

## 问题

全量验收负载下，App 的 ping/HTTPS 会被拖到超时；
负载停止后 App 自行恢复，说明不是永久 hung，而是资源竞争。

## 修复

- 监督器启动 App 后设置 PriorityClass=High；
- 已运行的 App 手动设置 High 验证通过；
- 健康检查与 API 在高负载下获得更高调度优先级。

## 验证

Get-Process PriorityClass：High

全量 34 仍需复跑验证。

版本号 2.11.216 → 2.11.217，缓存标记 2.11.217-app-priority。
