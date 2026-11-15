# App V2.11.243 发布说明

日期：2026-11-15
主题：本地 async worker 入口打点

## 改动

- `_agent_local_chat_async_worker` 入口写 `worker_start`（sid/job/dsh），用于确认受理后 worker 是否真正启动；
- 版本 2.11.242 → 2.11.243。

## 验证

- `py_compile` 通过；重启后探针读 `local_submit_trace.log`。
