# SA 守护专用会话修复（2026-11-30）

## 根因

- `_dsh_guard_loop` 使用 `_dsh_current_prompt`，把巡检任务投到当前 DSH 会话。
- 当前会话正在执行长任务时，gurad 仍会排队/插话；加上全权限 preset 同步，RPC 被占满。
- App 健康探测 20s 超时 → rpc_busy。

## 修复

- 新增专用守护会话：dgtf_memory/sa_guard_session.json。
- 首次使用时通过 DSH session/create 新建，owner=SA，source=sa-guard。
- 守护巡检改为 `_dsh_prompt_session(guard_sid, task, queue)`。
- 不再调用 `_dsh_current_prompt`；不插入用户当前对话。
- 守护会话创建失败则本轮暂停派发，不回退当前会话。

## 结果

- 守护任务与用户 DSH 会话隔离。
- 用户当前对话不会再被守护巡检注入。
