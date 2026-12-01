# Meta-DGTF App V2.16.310

## DSH 优先级闸门

- prompt 排队时状态轮询快速让路，避免持续抢占单通道。
- priority 等锁上限 25s；非 priority 在有等待者时立即降级返回。
