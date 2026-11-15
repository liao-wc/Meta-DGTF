# App V2.11.242 发布说明

日期：2026-11-15
主题：本地 async 入口 bind 限时 12s 并回退主会话

## 改动

- `_agent_local_chat_async`：`_agent_local_bind` 整体线程化 + **12s 上限**；超时改用 `app_state.main_session_id` 回退（纯本地读取，不触发 DSH RPC）；
- 依据：`local_submit_trace.log` 显示探针只写出 `before_bind` 后无下文（>60s），阻塞点确定在 bind；
- 版本 2.11.241 → 2.11.242。

## 验证

- `py_compile` 通过；重启后 async 探针应 <15s 返回（成功或明确错误）。
