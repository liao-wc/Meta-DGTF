# App V2.11.241 发布说明

日期：2026-11-15
主题：本地 async 入口分段打点（定位 90s 阻塞）

## 改动

- `dgtf_app/server.py` `_agent_local_chat_async` 增加 `before_bind/after_bind/before_lease/after_lease` 打点，写入 `dgtf_memory/local_submit_trace.log`；
- 原因：冷会话下 `/api/agent/local/chat/async` 实测 90s 仍超时，需要精确到段的耗时证据；
- 版本 2.11.240 → 2.11.241。

## 验证

- `py_compile` 通过；重启后一次探针即可读出各段耗时。
