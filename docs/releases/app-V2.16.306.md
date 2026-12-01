# Meta-DGTF App V2.16.306

## DSH prompt 优先级

- session/prompt 改为 priority=True、60s 超时。
- 避免状态轮询占用单通道导致任务提交 2s 排队超时。
