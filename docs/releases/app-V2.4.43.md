# App 2.4.43（2026-11-10，PATCH · 定时任务告警）

## 主题

App 定时任务列表顶部显示异常数量。

## 改动

- last_error 或 last_status != done 计入异常。
- 列表顶部「⚠ N 个定时任务异常」。
- 不改变调度逻辑。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除告警行；缓存串回退 2.4.42。
