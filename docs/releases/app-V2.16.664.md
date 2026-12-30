# App V2.16.664

## 版本策略：App 版本解冻

2026-12-30 用户明确解冻 App 版本：恢复按改动递增 `APP_VERSION` 并同步
`docs/releases/app-V<版本>.md`，可继续构建/发布 App Release。V2 判据 B4 从
「保持冻结 2.16.663」改为「已解冻且 ≥ 2.16.664（当前版本有发布说明）」；
README 的冻结口径同步改为解冻说明。

## 修复：两条 SA 统一入口的上下文/开关不一致

### 现象与根因

`/api/super_agent/unified/run` 有两条实现：HTTP 默认直调块与
`_super_agent_unified_run_impl`（webhook / retry / `dispatch=false` / 审批回放等）。
两条链各自维护一份 payload→ctx 白名单，长期漂移：

- impl 链缺 `task_class` / `prefer_backend` / `exclude_backends` / `autonomy*` /
  `native_tools` / `orchestration*` / `feedback_rl_*`，也没有路由预热（统计偏好、
  熔断排除、route trace）；
- 两条链都没有透传 V0.16.9 的 `sa.*` 开关（`hedge_after_ms`、`dispatch_cache`、
  `negative_ttl_s`、`record_stats`、`record_feedback` 等）与 V0.16.12 的
  `allow_web_fresh` / `allow_status_route` / `allow_research_route` /
  `allow_desktop_route`，以及 `ignore_circuit` / `ignore_*` / `allow_relay`；
- 同一条请求走默认直调或走 impl/webhook 时，路由意图、统计反馈与回退开关可能
  完全不同，参数面板/HTTP 调用方无法通过 payload 调优 SA。

### 修复

- 新增 `dgtf_engine/sa/app_context.py` 作为唯一入口契约：
  - `PAYLOAD_CTX_KEYS` 白名单 + `build_ctx(payload, root, run_id)`（纯函数）；
  - `prepare_routing(ctx, task, root, registry, payload)`：补 `task_class`、
    统计路由偏好、熔断排除、route trace；`dry_run`/`perf_probe` 只补 task_class，
    不写 trace/统计/熔断。
- `dgtf_app/server.py` 默认直调块与 `_super_agent_unified_run_impl` 都改调共用
  构建器/预热器；impl run 记录 `route_trace_id` / `task_class` / `permission`；
  原有 prefer_backend 显式指定不被统计偏好覆盖。
- 新增判据 `test_sa_v01616_app_context.py`（9 项）：白名单与默认值、不泄漏
  未知键、生产/dry-run 预热、显式 prefer 优先、熔断排除、统计选优、两条入口
  共用构建器静态契约、版本。

### 验证

- `python -m unittest dgtf_super_agent.tests.test_sa_v01616_app_context`：9 / 9 通过。
- `python -m py_compile dgtf_app/server.py dgtf_engine/sa/app_context.py` 通过。
- SA 全套：`Ran 1011 tests, OK (skipped=1)`（369.3s）。
- App 版本一致性 / 文件完整性 / supervisor_fresh（重启 App 后）通过；本地
  `fast_gate` 62/63，唯一红为 `stale_red_evidence`（本地自动生成的
  app_audit/ui_audit 新红，与本改动无关）。
- 干净 checkout 的 V2 CI 修复一并验证：4 个失败用例 + Windows 环境变量别名
  导致的双评用例均已隔离/修复；远端 CI 结果见 PR checks。

### 说明

只统一 SA 入口上下文与开关透传；未启用 `hedge_after_ms` / `dispatch_cache` 默认值
（仍为 0 / false），未改 App UI 结构。SA 版本同步到 V0.16.21。
