# App V2.15.91（2026-11-20）

## 全局性能优化 Round 19（DSH 消息/事件共享页缓存 + 消息快照降级）
- 新增 RPC 层共享缓存 `_dsh_session_page_cached`（2s，最多 8 个键）：当前会话消息、
  事件整段视图、「会话消息」共用同一次 `session/page`，不再各自重复打 DSH。
  DSH 高负载时单次 8-15s，多面板同时打开会被放大。
- `/api/dsh/current/messages` 改 stale-while-revalidate：有历史快照立即返回
  （stale=True/stale_ms），后台单线程刷新；无快照才同步（仅冷启一次）。
- 启动预热追加「当前消息」快照（25s 后台预算）。
- 无快照时返回 `warming: true` + 后台建（不再同步等 8-15s）。
- `_dsh_session_records` / `_dsh_session_messages` / `_dsh_session_steps`（任意会话视图）
  也统一走 session/list + session/page 共享缓存。
- 字段不变（降级时新增 stale/stale_ms；首建时新增 warming）。

## 验证
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
