# App 2.16.1 全量验收回归 · Round 40（2026-11-20 夜间）

> Round 38/39 改了 App 运行时（小接口缓存、goals slim + app.js），本轮跑 50 步
> 完整验收确认无回归：**PASS 49 / SKIP 1 / FAIL 0**（exit 0，约 22min）。

## 1. 完整验收（App 2.16.1，21:49-22:12）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fast_gate | 42.3s | PASS（38/38） |
| app_perf_budget | 3.9s | PASS（18 项延迟+体积预算） |
| v2_tests | 265.2s | PASS |
| app_selftest | 44.0s | PASS |
| fused_full_chain | 511.7s | PASS |
| auto_mode_local / e2e_app_local | 77.8s / 99.1s | PASS |
| sa_arch_e2e / sa_autonomy_gaps | 0.7s / 32.4s | PASS |
| fx_anchor_replay | 0.3s | SKIP（历史包缺失，唯一 SKIP） |

**FINAL ACCEPTANCE: PASS 49 / SKIP 1 / FAIL 0（50 steps）→ ALL GUARDS PASS**
`docs/acceptance_latest.json` 已更新（22:12，App 2.16.1）。

## 2. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 22.6ms） |
| audit_snapshot_numbers | 23/23 |
| 系统检查 | ok=true，26 项，fails=[] |
| 版本 | App **2.16.1**（本轮无运行时改动，仅验收回归） |

## 3. 说明

1. 本轮覆盖 Round 38（sa_skills/learning/improvement_actions 缓存）与 Round 39
   （goals slim + app.js 改动）之后的完整链路，UI 无破图/无回归。
2. fused 511.7s / e2e 99.1s 属正常波动（LLM 争用窗口差异）。

## 4. 后续

1. 质量 KPI 引擎侧可修项（过程合同/证据覆盖/跨视角一致性）仍是质量迭代重点。
2. 大响应已基本收敛（goals 1.4MB→46.9KB）；其余 348-700KB 均为列表本体数据。
