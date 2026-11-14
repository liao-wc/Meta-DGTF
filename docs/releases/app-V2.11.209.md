# App V2.11.209 发布说明

日期：2026-11-14
主题：验收子进程脱离控制台 / 高负载结果记录

## 改动

full_check.py 的套件子进程在 Windows 增加：

- CREATE_NO_WINDOW
- CREATE_NEW_PROCESS_GROUP
- DETACHED_PROCESS
- CREATE_BREAKAWAY_FROM_JOB

目标是避免全量运行期间套件进程被控制台 Ctrl+C / Job 关闭事件终止（0xC000013A）。

## 当前验证

专项可过：

- team（children_done=3）
- team_aggregation（3 子会话，三角度）
- runtime
- local_run
- outbox_preflight

完整 33 套仍受共享高负载影响：

- 最新尝试 runtime rc=1；
- 历史尝试 worktree/team 被 0xC000013A 终止；
- 未获得 33/33 证据，不虚报。

版本号 2.11.208 → 2.11.209，缓存标记 2.11.209-suite-detach。
