# App V2.16.643

## 迭代：SA 任务级 Trace 可观测性（对齐 OpenTelemetry GenAI 语义约定）

### 背景（2026 前沿实践）

- 2026 年 Agent 可观测性的最小单位从「单次请求」转为「任务/轨迹」：只看终态会掩盖
  「答对但调了 3 次删除工具 / 翻了 5 页分页」这类退化；OTel GenAI 语义约定
  （`gen_ai.operation.name` / `gen_ai.system` / `gen_ai.agent.name` 等）成为事实标准；
- trace 视作受监管数据：默认只落脱敏元数据（task 仅存 sha256 + 字符数），不落
  task/final 原文。

### 实现

- 新增 `dgtf_engine/sa/run_trace.py`（纯本地、无 OTel SDK 依赖）：
  - `build_trace(run)`：run → span 树（`agent.run` → `agent.attempt` × N →
    `tool.*` / `event.*`），属性对齐 `gen_ai.*`，含 duration_ms、attempt 数、
    mandate_id/source、stop_reason、backend、owner；
  - `export_trace(run, root)`：幂等追加 `dgtf_memory/sa_traces/traces.jsonl`
    （按 run_id 去重，最多保留 2000 行，原子替换）；
  - `read_traces(root, limit)`：返回最近轨迹 + 汇总（status_counts、avg/p95 duration、error_rate）。
- `dgtf_app/server.py`：
  - `_sa_async_save()` 收口时调用 `export_trace`（失败静默，不打断主链路）；
  - `_sa_async_save()` 同时统一 `total_store.ticket_upsert(run)`：原先只有
    `_unified_control_save` 路径写 tickets 表，local_hybrid 快答等只走 `_sa_async_save`
    的 run 不落 ticket，导致运行时判据偶发红；
  - 新增 `GET /api/super_agent/traces?limit=N` 只读接口。
- 判据：`scripts/test_sa_trace.py` 14 项（schema/span 树/OTel 属性/脱敏/幂等/汇总）；
  `super_agent_runtime_check.py` 增加 `trace.exported`（28→29 项）。

### 验证

- `test_sa_trace.py` 14/14；SA 运行时 29/29；`fast_gate` 61/61；`app_audit` 65 项 ok。
- 真实 run 收口后 `/api/super_agent/traces` 能查到对应 run_id 与 `agent.run` span。

### 影响面 / 回滚

- 新增模块与只读接口、收口处一个 try/except 调用；不改现有执行路径与返回契约。
- 回滚：移除 `run_trace.py`、收口调用与 `/api/super_agent/traces` 路由，回退版本号与文档。
