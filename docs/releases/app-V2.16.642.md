# App V2.16.642

## 修复：SA Mandate/来源门禁从死代码恢复接线，统一运行时判据回归

### 怎么发现的

`scripts/super_agent_runtime_check.py` 28 项里有 7 项红；逐项复查发现：

- `_super_agent_authorize()`（source 白名单、危险动作需确认、生成 mandate）在
  `dgtf_app/server.py` 中**只定义、没有任何调用点** —— 判据 `mandate.source_denied`
  实测 `source: "untrusted"` 仍照常执行并回答；`danger` 任务靠后续 action governor
  偶然拦住，门禁本身失效。
- `total_store.mandate_create()` 同样没有调用点；`mandates` 表只剩 2026-11-17 的旧记录，
  新 run 没有 mandate 附加，`mandate.attached / mandates.persisted` 必红。
- `/api/super_agent/dsh_jobs` 在 DSH RPC busy 时直接返回 `ok=false` 且没有计数/会话字段，
  而 App 的 DSH 健康快照早已把 rpc_busy 视为「忙而非挂」，判据与系统口径不一致。
- `quick_answer.ticket / worker.workspace` 仍按旧 worker attempt 路径断言；当前
  `local_hybrid / backend_dispatch` 直答是设计内的快车道，不会生成 worker_dir。

### 修法

- `/api/super_agent/unified/run` 入口一律先走 `_super_agent_authorize(payload, task)`：
  source 不在白名单 → 403 `unauthorized_source`；危险任务无 `confirm_danger` →
  403 `dangerous_action_requires_confirmation`；通过的 mandate 放入请求线程局部。
- run 规整 `_normalize_sa_run()` 与落盘 `_sa_async_save()` 都调用 `_sa_bind_mandate()`：
  把 mandate 贴到 run 上并用 `ticket_id=run.id` 幂等写入 `total_store.mandates`。
- `dsh_jobs` 在 RPC busy/timeout 时返回 `ok=true + warming/degraded` 快照
  （字段齐全、运行数 0），与 DSH 健康判据一致；真实数据恢复后照常返回。
- 运行时判据更新：ticket 看统一终态 `ticket_stage + owner`（attempt 存在时仍须为 1）；
  worker 工作区只在确有 worker/local_agent attempt 时才要求；脚本新增
  `--json-out docs/super_agent_runtime_latest.json` 落证据。

### 验证

- `super_agent_runtime_check.py --json-out docs/super_agent_runtime_latest.json`：
  28/28 全绿（source 拒绝、危险拒绝、mandate 附加+持久化、dsh_jobs 快照均通过）。
- `fast_gate` 61/61；`app_audit` 65 项 ok；README/快照数字一致。

### 影响面 / 回滚

- 只改 `dgtf_app/server.py` 的 SA 门禁/落盘/dsh_jobs 三处 + 运行时判据脚本；
  回滚需还原这些改动并回退 `APP_VERSION` / 缓存串 / 文档版本号。
- 白名单外的内部调用方会被 403 拒绝，需显式改为 `app/ui/api/webhook/dsh*` 之一。
