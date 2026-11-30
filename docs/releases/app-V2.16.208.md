# Meta-DGTF App V2.16.208

## DSH RPC 根治

- RPC 客户端单飞：同一进程同一时刻只允许一个 DSH RPC，避免并发排队一起超时。
- 忙时快速失败：客户端锁/熔断直接返回 dsh_rpc_busy，不再阻塞 20 秒。
- 超时熔断：单次 RPC 超时后 8 秒内后续调用快速失败。
- deep health 不再同步长探：有缓存立即返回（<100ms），后台刷新；无缓存才短超时探测。
- 健康探测超时从 5/10/20 秒缩短为 2.5/4 秒，最多 2 次。
- 诊断字段 rpc_client：circuit_open / busy_left_s / timeouts / busy_skips。
- DSH 重启后守护会话轮换：旧回执自动清理，不再阻塞后续巡检。
