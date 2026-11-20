# App V2.15.84（2026-11-20）

## 全局性能优化 Round 12（DSH 事件轮询降级）
- `/api/dsh/current/events` 的 `session/page` RPC 增加 8s 预算；超时/失败时若存在
  最后一次成功快照，直接返回旧数据（`stale=True`、`stale_ms`），不让 UI 轮询被
  DSH 高负载（当前 2400+ 会话，单次 2-20s）卡住几十秒。
- 成功响应继续写入最后快照；没有快照时才返回 502。
- 不改事件字段（新增 stale/stale_ms 仅降级时出现）。

## 验证
- 轮询首次可能仍等待 DSH（最多 8s），之后命中 3s/6s 缓存或降级快照；
  收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
