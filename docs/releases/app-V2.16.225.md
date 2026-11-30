# Meta-DGTF App V2.16.225

## health 第三阶段

- hybrid_chain.health_snapshot 改为 5 分钟 SWR 缓存 + 后台预热。
- 避免首次 import microAgents 时 health 阻塞约 18 秒。
- full health 的缓存可持续刷新，不再长期 stale。
