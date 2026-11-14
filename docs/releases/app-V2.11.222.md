# App V2.11.222 发布说明

日期：2026-11-14
主题：/unified/run 前置权限预热后台化（请求不再被 DSH 拖住）

## 改动

- `dgtf_app/server.py` `_super_agent_unified_run`：`_sa_full_access_bootstrap()` 改为**后台线程**执行；
- 背景：该函数逐个会话下发 `/permission danger-full-access`（每个最长 30s），DSH 慢时会把 `/api/super_agent/unified/run` 拖到 60s+，导致 `timeline` 去重等请求超时；
- 版本 2.11.221 → 2.11.222。

## 验证

- `py_compile` 通过；重启后测量 `mode=local` 的 run 请求时延（预期 <1s 返回 run id）。
