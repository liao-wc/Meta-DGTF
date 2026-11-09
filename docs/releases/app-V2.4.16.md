# App 2.4.16（2026-11-10，PATCH · cron 定时）

## 主题

定时任务支持 5 字段 cron 表达式。

## 改动

- mode=cron；cron 支持 *、*/n、list、range。
- App 输入支持 cron */5 * * * *。
- 保留 interval/daily、并发 3、错过补偿、dry/read-only 默认。

## 验证

- cron */5 下一次 = 06:24
- cron 30 6 下一次 = 06:30
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 cron 模式；缓存串回退 2.4.15。
