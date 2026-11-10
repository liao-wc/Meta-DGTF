# App 2.4.52（2026-11-10，PATCH · 标题告警）

## 主题

定时任务异常时，浏览器标题显示告警数。

## 改动

- refreshDgtfScheduleBadge 同步设置 document.title。
- 有异常：⚠N · Meta-DGTF · 个人工作台
- 无异常：Meta-DGTF · 个人工作台

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 title 设置；缓存串回退 2.4.51。
