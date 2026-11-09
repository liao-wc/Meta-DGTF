# App 2.4.42（2026-11-10，PATCH · 定时错误显示）

## 主题

定时任务列表显示 last_error 摘要。

## 改动

- 列表行：status | err=前80字符 | task。
- 与 last_status/retry 联动。
- App.js 无新增依赖。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 err= 展示；缓存串回退 2.4.41。
