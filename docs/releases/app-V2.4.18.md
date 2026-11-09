# App 2.4.18（2026-11-10，PATCH · 定时任务时区偏移）

## 主题

定时任务 cron/daily 支持 tz_offset（相对服务器本地时间，分钟）。

## 改动

- add_schedule 增加 tz_offset，范围 -840..840。
- cron/daily 计算按偏移后的本地时间。
- API 透传 tz_offset。
- 默认 0 = 服务器本地时区。

## 验证

- cron 06:30 tz0 = 06:30
- tz+480 偏移后 = 22:30（相对本地）
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 tz_offset；缓存串回退 2.4.17。
