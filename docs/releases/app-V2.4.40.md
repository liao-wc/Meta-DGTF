# App 2.4.40（2026-11-10，PATCH · 定时任务重试）

## 主题

定时任务失败后 60s 重试，最多 3 次。

## 改动

- 新增 retry_count / last_error。
- 成功重置 retry_count=0。
- 失败且 retry<=3：next_run=now+60。
- 超过 3 次：回到正常 interval。

## 验证

- 重试策略单元验证 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除重试字段；缓存串回退 2.4.39。
