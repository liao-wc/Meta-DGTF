# App V2.12.0 发布说明（2026-11-17）

- App：**2.12.0**
- Super Agent：**V0.11.0**
- 引擎：**V2.4.1（未改）**
- 主题：Super Agent 架构重写为 DGTF 完整架构（11 层）

## 一、这次改了什么

把 Super Agent 的主入口（`POST /api/super_agent/unified/run`，`dispatch=true`）从三层调度（路由/调度/执行）改成 DGTF 的 11 层：

```text
哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎
→ 输出调度 → 发布前五段审计 → 产物发布 → 发布后验收 → 外部验证
```

关键点：

1. **层是执行路径，不是展示字段**：答案先写 staging，经五段审计，通过才发布；审计 fail 不产生正式产物。
2. **纯对话答案不变**：L6 默认 hybrid，只在有可引用证据/显式不确定性/动作时追加补充段；普通问答与后端原答案逐字一致。
3. **四层引擎可插拔**：`backend_chain`（现有后端链）/ `agent_loop`（现有四层工具循环）/ `dgtf_engine`（DGTF 生产引擎）/ `dry`。引擎仍是 L5 适配器，不作为 SA 内核依赖。
4. **旧链不重写**：`dispatch=false` / `mode=team/v2/local` 内部保持；终态由 `wrap_terminal_run` 补 11 层信封（`legacy=true`，runtime 段 warn），保证所有 SA run 都有架构记录。
5. **产物可追溯**：每 run 落 `dgtf_memory/super_agent_runs/<run_id>/`，含 `answer.md / run.json / audit.json / acceptance.json / external.json / trace.ndjson`；失败保留 `_staging/BLOCKED.json`。
6. **外部验证**：默认 `unverified`；架构卡提供“签署通过 / 部分通过 / 不通过”，人类签署 `authority=human_signoff` 最高权。
7. **回滚**：`DGTF_SA_ARCH=0` 一键退回旧 dispatch。

## 二、代码落点

| 内容 | 位置 |
|---|---|
| 11 层实现 | `dgtf_super_agent/src/dgtf_arch/`（15 个模块） |
| 主流程 | `dgtf_super_agent/src/dgtf_arch/pipeline.py` |
| App 接线 | `dgtf_app/server.py`：`_sa_arch_run` / `_sa_async_save` 收口 / `/api/super_agent/arch/signoff` |
| 架构卡 | `dgtf_app/static/app.js` 11 层 + 外部验证签署 |
| 架构文档 | `docs/super_agent_architecture.md` |
| ADR | `docs/dgtf_architecture_adoption_20261117.md` |
| 旧三层快照 | `docs/reports/super_agent_architecture_3layer_2.11.md` |

## 三、验证（本轮实测）

| 项 | 结果 |
|---|---|
| SA 单测 | **264 / 264 PASS（skipped=1）** |
| fast_gate | **33 / 33 PASS** |
| SA 架构契约门 | PASS |
| SA run 契约 | PASS |
| SA 动态调度判据 | PASS |
| SA 前后端契约审计 | 正向无缺字段 |
| App 语法 | `server.py` / `app.js` 通过 |
| App 版本一致性 | `app_version_check.py` PASS（版本 2.12.0） |
| file_integrity | 0 bad |
| 全量验收 `--skip-service` | 31 PASS / 9 SKIP / 2 FAIL（2 FAIL 为根目录缺 `_mk_guard_fix_selftest.py` / `_mk_fresh_selftest.py`，非本次架构回归） |
| E2E（dry_run） | **PASS**：run `sa-dd1711fc02`；11 层 / 发布 / 架构卡 / signoff 全绿（零 API 成本） |

## 四、诚实边界

- `backend_chain` 不假装跑四层：只有 lane 1 + 确定性 all，0/both 明确 `skipped`。
- `dgtf_engine` 的 lane 产物由引擎决定；SA 只写产物链接，不改写引擎产物。
- 旧链的 runtime 审计是后补的（`runtime.trace=warn`），不冒充实时 trace。
- 外部验证默认 `unverified`；AI/规则结果不是真值。
- 本次不做视觉重设计；只加 11 层架构卡与签署按钮。

## 五、升级/回滚

- 升级：重启 App 即加载 2.12.0；新 run 自动走 11 层。
- 回滚：设置 `DGTF_SA_ARCH=0` 后重启 App；旧 dispatch 恢复，架构只留 `arch.disabled=true` 标记。
