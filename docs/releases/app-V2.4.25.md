# App 2.4.25（2026-11-10，PATCH · 自然语言定时）

## 主题

定时任务输入支持简单中文自然语言。

## 改动

- 每N分钟 → interval N*60
- 每小时 → interval 3600
- 每天 HH:MM → daily
- 保留 daily HH:MM / cron 表达式
- 仍保持 dry/read-only 默认与安全策略

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除自然语言解析；缓存串回退 2.4.24。
