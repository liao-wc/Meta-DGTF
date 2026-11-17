# ADR：Super Agent 采用 DGTF 完整架构（11 层）

- 日期：2026-11-17
- 状态：已实施（App 2.12.0 / SA V0.11.0）
- 相关：2.11.362（SA 可触发引擎 + 产物旁路）、2.11.363（四层编队视图，已 revert）

## 背景

2.11.x 的 Super Agent 主入口是三层调度：路由 → 调度 → 执行，答案直接返回。
2.11.362 让 SA 能触发 DGTF 引擎，并以 `.sa_link.json` 旁路记录产物归属；两条线并行。
2.11.363 试图把舰队“按 DGTF 四层编队”，但只是在 `dispatch()` 里加了一个 `plan_by_layer` 展示视图，执行路径没变，随后被 revert。

用户要求：**把 Super Agent 的架构重写成 DGTF 的完整架构**。

## 决策

在 `dgtf_super_agent/src/dgtf_arch/` 实现 DGTF 完整架构的 11 层，并让 `dispatch=true` 主入口真实经过：

```text
交互 → 编排 → oracle → 引擎 → 输出调度
→ staging → 五段审计 → 发布 → 验收 → 外部验证
```

关键取舍：

1. **层是执行路径，不是标签**：答案先 staging，审计 fail 不发布；不是“先写产物再补审计侧车”。
2. **SA 自实现 11 层**：不把 `dgtf_engine/dgtf_v2` 作为 SA 内核依赖；引擎只作为 L5 的 `dgtf_engine` 适配器，保持 2.11.362 的两条线边界。
3. **保留旧链**：`dispatch=false` / `team` / `v2` / `local` 内部不重写；在 `_sa_async_save` 终态由 `wrap_terminal_run` 补 11 层信封（legacy=true，审计 warn，发布 partial），保证所有 SA run 都有架构记录。
4. **不增加付费调用**：L0-L4/L6-L10 是确定性/本地；L5 只在现有链本就会选 remote 工具执行时启用 `agent_loop`。
5. **不破坏 App 契约**：run 仍含 `final/backend/stop_reason/attempts/plan/timeline`，新增 `arch`；端点 URL 不变。

## 被否决的方案

| 方案 | 否决原因 |
|---|---|
| 只加 `layers` 展示字段 | 2.11.363 已证明是“新黑箱”：执行没变，说不清为什么 |
| 让 SA 全量改走 DGTF 引擎 | 引擎是分钟级研究链，不适合日常对话；且会让 SA 失去独立性与降级能力 |
| 大爆炸删除旧链 | App 有 70+ SA 端点与 5 套任务系统；先保兼容、再收口 |
| 把 `dgtf_v2` 作为 SA 内核 import | 引擎版本变动会直接打穿 SA；违反“两条线” |

## 后果

- 新增 `dgtf_arch` 15 个模块、约 2k 行；App server 仅改 dispatch 两处 + 收口钩子 + 两个端点。
- 新增产物目录 `dgtf_memory/super_agent_runs/<run_id>/`（gitignored）。
- 新门禁：`scripts/test_sa_architecture_contract.py`（fast_gate + final_acceptance）、`scripts/test_sa_arch_e2e.py`（服务在线时）。
- 回滚：`DGTF_SA_ARCH=0`。
- 剩余工作：`mode=team/v2/local` 的内部迁移；UI 目前只展示 11 层卡与签署按钮，不做视觉重设计。

## 证据

- `docs/super_agent_architecture.md`（新 11 层文档）
- `dgtf_super_agent/tests/test_dgtf_arch_*.py`
- `docs/reports/super_agent_architecture_3layer_2.11.md`（旧三层快照）
