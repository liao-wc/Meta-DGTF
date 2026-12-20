# App V2.16.655

## 修复：route/preview 判「确定性直答」，unified/run 却落到后端调度挂起

### 发现

`super_agent_router_check.py` 超时 75s+。复现：`/api/super_agent/route/preview` 对
「你好」返回 `executor=answer, source=deterministic, quick_answer=...`，
但 `/api/super_agent/unified/run` 却以 `mode=dispatch, owner=backend_dispatch` 进入
后端调度，DSH/本地模型不可用时直接挂住——同一任务两套路由（预览 vs 执行不一致）。

### 修复

- `_super_agent_unified_run_impl` 与 HTTP `unified/run` 入口（含 async 分支之前）：
  对 `_sa_quick_answer(text)` 命中的小任务（无 actions/attachments）直接产出
  `kind=answer` 的确定性 run（含 `route_decision`、source/actor/source_context、
  mandate 绑定、ticket/outbox 镜像、async/control 双落盘）。
- 与 route/preview 共用同一个 `_sa_quick_answer` 判定，消除双路由漂移。

### 验证

- `super_agent_router_check.py` 全绿；`fast_gate` 61/61；`selftest` 627/627；eval 10/10。
- SA runtime 29/30（唯一失败仍是外部 GITHUB_TOKEN 401 的 outbox.preflight）。

### 影响面 / 回滚

- 只短路确定性小任务，复杂任务仍走原 11 层；回滚需移除该早退块并回退版本。
