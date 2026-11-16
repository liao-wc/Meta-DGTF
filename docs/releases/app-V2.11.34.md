# App V2.11.34 发布说明

日期：2026-11-13
主题：DSH 健康探针并发去重与缓存复用（负载下不再误判 not_dsh）

## 背景

DSH 是单进程，同时承载 GUI、App 探针、执行会话与 Super Agent 工具调用。多会话/长工具
调用时 RPC 实测可达 8~10s；而 App 存在多条探测来源（后台刷新、深探、自愈、验收脚本），
并发探测会互相抢资源，把偶发慢放大成 `state=not_dsh`，进而拖垮统一总控组件健康、
自愈与恢复判定。

## 改动

- 新增 `_DSH_PROBE_LOCK`：`_dsh_health_probe_once` 真探同一时刻只跑一个；
  抢不到锁的调用直接复用上次快照（标记 `probe_reused=True`），不再叠加探测。
- `_DSH_HEALTH_TTL` 20s → 45s：降低后台刷新频率，减少对忙时 DSH 的额外压力。
- `_dsh_health_snapshot(deep=True)` 抢不到深探锁时：若最近快照为 ok，则复用该快照
  （标记 `busy_reused_cache`），不再直接把 ok 改成 false。
- 保留真实判据：单次探测仍要求 HTTP 端口 + 签名 RPC `session/list` 结构命中；
  真的 DSH 挂掉时端口/RPC 判据仍会判红。

## 验证

- `python fast_gate.py` 31/31 PASS（探针判据未改动）。
- 隔离矩阵 10/10 PASS（含 dsh_health/components/heal/recovery）。
- 连续 `/api/dsh/health?deep=1` 调用稳定 ok。
