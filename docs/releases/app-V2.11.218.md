# App V2.11.218 发布说明

日期：2026-11-14
主题：统一运行请求的隔离准备加 15s 上限（防请求挂死）

## 改动

- `dgtf_app/server.py` `_super_agent_unified_run` 本地分支：`_worker_isolation_prepare()` 改为线程执行 + **15s 上限**，超时/异常则退回无隔离执行（记录 `isolation_error`），不再阻塞整个 run 请求；
- 背景：并发与大仓库下 git worktree 准备可能阻塞数十秒，导致 `/api/super_agent/unified/run` 请求超时（验收 `timeline` 去重、`local_sa_e2e` 等均受此影响）；
- 版本 2.11.217 → 2.11.218，缓存串 `2.11.218-a`。

## 验证

- `py_compile` 通过；待重启后观察 run 请求是否稳定快速返回。
