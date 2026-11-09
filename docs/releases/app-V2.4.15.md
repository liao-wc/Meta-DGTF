# App 2.4.15（2026-11-10，PATCH · 每日定时）

## 主题

定时任务支持每日固定时间，而不仅是固定间隔。

## 改动

- mode=interval / daily。
- daily 使用 at_time=HH:MM，自动计算下一次触发。
- App 输入支持 daily 06:30。
- 仍保持 dry/read-only 默认、并发上限 3、错过补偿。

## 验证

- daily 调度 next_run 计算 PASS
- API add/list/delete PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 daily 模式；缓存串回退 2.4.14。
