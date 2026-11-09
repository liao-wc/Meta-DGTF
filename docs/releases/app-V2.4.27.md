# App 2.4.27（2026-11-10，PATCH · cron 校验）

## 主题

非法 cron 表达式不再 500，返回结构化错误。

## 改动

- add_schedule 对 _next_run 异常捕获。
- 返回 invalid_schedule 错误，不写坏任务。
- 合法 cron 行为不变。

## 验证

- 非法 cron 返回 ok=false PASS
- 合法 cron 创建 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除异常捕获；缓存串回退 2.4.26。
