# Meta-DGTF App V2.16.340

## App 重启限流

- /api/app/restart：1 小时最多 3 次，持久化限制。
- 超限返回 429 + retry_after_s，保留 busy 409 语义。
- 满足 guard restart_rate_limit 结案条件。
