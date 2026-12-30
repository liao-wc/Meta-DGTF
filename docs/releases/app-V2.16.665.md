# App V2.16.665

## 主题：SA 控制面/只读诊断接线 + 小SA 写入口 CSRF 加固

### 新增：SA 后端只读健康诊断

- `GET /api/sa/backends/health?task_class=chat`：只读聚合，
  - 每后端 `health`（task_class class 行优先；无该类回退聚合，
    `class_scoped` 标明来源）、`aggregate_health`；
  - `circuit_blocked` / `blocked`；顶层 `circuit` 带 active/expired/cooldown；
  - `negative_cache`（条数/剩余 TTL，不泄露 task 指纹）；
  - `dispatch_cache`（`initialized=false` 时不懒建，只报配置/env 与 TTL）；
  - 不调用 `available()`、不写 ActionStats/熔断/缓存文件。
- 引擎入口：`dgtf_engine.sa.backend_dispatch.sa_health_report(root, task_cls, registry)`。

### 修复：熔断复位与 ignore_circuit

- `POST /api/sa/backends/circuit/reset` 现在：
  - 走 `_guard(mutate=True)`（Origin/CSRF 白名单）；
  - 接收 `backend` + `task_cls`：按后端清所有 class 键，或按 task_cls 选择性复位；
  - 返回 `last_reset.removed`，不再“静默空操作却 ok=true”。
- App unified 入口 `ignore_circuit=true` 不再被 `prepare_routing` 自动熔断排除覆盖；
  自动熔断标记 `auto_circuit（failing_backends）` 与人工 `excluded_by_ctx` 区分。

### 安全：小SA 写入口统一 `_guard(mutate=True)`

- `/api/self/learning`、`/api/self/host/refresh`、`/api/self/messages/push`、
  `/api/self/chat`、`/api/self/deps`、`/api/self/iterate`、`/api/self/learn`、
  `/api/self/reflect`、`/api/self/control` 都补 Origin/CSRF 校验；前端 `api()`
  已统一带 `X-CSRF-Token`，同源页面调用不受影响。
- `/api/self/iterate`（任意 test_cmd + merge/rollback）不再豁免 CSRF/Origin。

### 说明

- App 版本解冻后正常递增：2.16.664 → **2.16.665**（缓存串 2.16.665-release）。
- 引擎 SA 版本 V0.16.24；小SA 自迭代审批硬门/路径保护/rollback abort 在
  V0.16.19–V0.16.20，熔断控制/健康诊断在 V0.16.21。
- 验证：SA 全套 1062+ tests；App 健康检查/version_check/file_integrity 通过；
  远端 CI 为准。
