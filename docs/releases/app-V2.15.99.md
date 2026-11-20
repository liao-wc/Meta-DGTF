# App V2.15.99（2026-11-20）

## 全局性能优化 Round 33（慢只读聚合 SWR + 启动预热）
- 新增 `_swr_cached()`（stale-while-revalidate）：有旧值立即返回、后台单线程刷新，
  冷启动由启动预热建首值。
- 接入：`/api/agent/v2main/health`（1.2s）、`/api/agent/v2main/history`（0.69s）、
  `/api/agent/eml`（0.07s）、`/api/agent/fullchain/history`（0.07s）、
  `/api/agent/backends`（0.04s）、`/api/chats`（0.57s）。
- 这些接口在 App 启动预热中先算一次：首次打开面板直接命中旧值，不再等聚合。

## 验证
- 重启后实测上述接口首查延迟；收尾跑 fast_gate/app_full_check/系统检查/perf 门。
