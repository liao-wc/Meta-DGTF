# App V2.11.220 发布说明

日期：2026-11-14
主题：/api/health 冷启动立即返回（修复“预热被误判挂死”）

## 改动

- `dgtf_app/server.py` `_app_health_fast()`：无缓存时不再同步执行 `_app_health()`（会探测 DSH/git/守护，冷启动可能被 DSH 锁阻塞数十秒），而是立即返回最小快照（`cold_start=true`、`dsh.state=warming`）并后台预热；
- 背景：这是守护误判“挂死→杀掉重启”的直接诱因，形成 App 重启风暴；
- 版本 2.11.219 → 2.11.220，缓存串 `2.11.220-a`。

## 验证

- `py_compile` 通过；冷启动时 health 应立即返回（<1s），随后 1–2s 内后台刷新为完整读数。
