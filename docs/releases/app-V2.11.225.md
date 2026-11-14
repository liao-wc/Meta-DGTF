# App V2.11.225 发布说明

日期：2026-11-14
主题：孤儿回收宽限期覆盖“受理即返回”的启动窗口

## 改动

- `dgtf_app/server.py` `_super_agent_orphan_reconcile`（watchdog 孤立任务回收）：宽限从 `age<10s` 提升到 **`age<90s`**；且 `queued/running` 状态下 **300s** 内不判 worker 丢失；
- 背景：2.11.223 改为“受理即返回 + 后台提交”后，watchdog 可能在后台线程提交前就把任务标为 `interrupted（worker 丢失）`，`batch_stress` 因此出现任务 2 中斷；
- 版本 2.11.224 → 2.11.225。

## 验证

- `py_compile` 通过；重启后 `batch_stress` 应不再出现 3 秒内的 interrupted。
