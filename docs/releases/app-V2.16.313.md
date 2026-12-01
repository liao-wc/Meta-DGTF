# Meta-DGTF App V2.16.313

## DSH 拥塞治理

- session/list 单次 3-5s（2800+会话）：RPC 缓存延长到 60s。
- 健康探针复用缓存，不再每轮抢占单通道。
- UI 流轮询 200ms → 1s，任务 prompt 不再被饿死。
- 本地只读工具快路保留。
