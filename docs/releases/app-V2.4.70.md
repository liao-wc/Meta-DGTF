# App 2.4.70（2026-11-10，PATCH · 复核导出/健康通知）

## 主题

复核记录 JSON 导出；全链路健康告警浏览器通知。

## 改动

- 「导出复核」按钮：下载 agent-reviews-<sid>.json。
- 全链路 health.alerts 变化时，授权后发 Notification。
- 不改后端接口。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除按钮/通知；缓存串回退 2.4.69。
