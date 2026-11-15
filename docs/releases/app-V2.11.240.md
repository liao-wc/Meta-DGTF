# App V2.11.240 发布说明

日期：2026-11-15
主题：新本地会话的 DSH 建会话限时回退（async 入口不再 60s+）

## 改动

- `dgtf_app/server.py` `_agent_local_bind`：`session/create` 只尝试 1 次、超时 30s → **10s**；`/permission` 下发 15s → **5s**；失败快速回退主会话；
- 背景：新本地会话（如验收 `local-e2e-*`）走独立会话创建 + 权限下发，冷启动下超过 60s，导致 `/api/agent/local/chat/async` 超时（`The read operation timed out`）；
- 版本 2.11.239 → 2.11.240。

## 验证

- `py_compile` 通过；重启后 `local_sa_e2e` 的 async 提交应在 ~15s 内返回。
