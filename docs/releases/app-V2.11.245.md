# App V2.11.245 发布说明

日期：2026-11-15
主题：DSH 自动锁改为 5s 限时 + 缓存兜底

## 改动

- `_ensure_dsh_web_base()`：`with _DSH_AUTO_LOCK`（无超时）改为 `_TimedLock(..., 5s)`；锁忙时直接返回 `_DSH_WEB_BASE_CACHE` 或 `dgtf_memory/dsh_web_url.txt`；
- 背景：guard/watch 线程持有该锁时，本地 bind 与执行派发会无限等待，表现为 task 长期 running；
- 版本 2.11.244 → 2.11.245。

## 验证

- `py_compile` 通过；重启后 `local_sa_e2e` 应恢复。
