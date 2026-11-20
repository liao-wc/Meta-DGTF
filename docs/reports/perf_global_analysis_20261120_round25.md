# 全量验收回归与功能缺口记录 · Round 25（2026-11-20 傍晚，App 2.15.96）

> 本轮在 LLM 可用窗口复跑完整验收：**PASS 47 / SKIP 1 / FAIL 1**，仅 e2e_app_local 的
> E10c（三出口就绪原因不一致）判红。前两轮红项 app_selftest、sa_arch_e2e 均已 PASS。

## 1. 完整验收结果（步耗时合计约 1,918s ≈ 32min）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fused_full_chain | 1,232.1s | PASS |
| v2_tests | 175.2s | PASS |
| e2e_app_local | 217.0s | **FAIL（17/18）** |
| auto_mode_local | 148.6s | PASS |
| app_selftest | 58.6s | **PASS**（Round 21 红项已修） |
| fast_gate / judge_fastfail / train_guard / sa_autonomy_gaps | 29.5 / 39.5 / 19.8 / 26.2s | PASS |
| **sa_arch_e2e** | **0.7s** | **PASS**（Round 22 红项已修） |
| fx_anchor_replay | 0.2s | SKIP（历史包缺失） |

结论：49 步中 47 PASS、1 SKIP（合理原因）、1 FAIL（新发现的功能缺口）。

## 2. 新发现功能缺口：e2e_app_local E10c

`check(E10c 三出口同源：quality / decision_trace / answer_summary 的就绪原因一致)`

| 出口 | 实际值（截断） |
|---|---|
| `quality.answer_ready_reason` | `逐层 solve gate 命中：契约覆盖=1.0；仍需外部验证/人类签署，不能…` |
| `decision_trace.answer_ready_reason` | `未就绪：过程合同=未通过，原始就绪=否，答案质量=unverified，题型=f…` |

根因方向：引擎 V2.4.1 内 `answer_ready_reason` 有 20+ 处写入点：V2.2.11 补丁在 27.5k 行
做过一次三出口同步，但后续阶段（28.5k / 32.3k / 33.8k 行附近）会再次改写不同出口，
真实长链路里最终值出现分叉。属**引擎功能一致性**问题，不是 App/性能改动引入；
修复需引擎侧收敛「唯一 reason 出口」并加单测，建议单独排期（涉及引擎版本号）。

证据：`docs/e2e_app_local_latest.json`（ok=false, 18 checks, 1 fail）、
`docs/acceptance_failed_latest.json`（PASS 47 / SKIP 1 / FAIL 1）。

## 3. 前 24 轮性能成果（仍有效）

| 指标 | 结果 |
|---|---|
| SA chat p95 / p50 | 42.5-48.8ms / 34.7-38.6ms（M0 基线 45.6 / 37.4） |
| App 面板接口 | pareto 6.5ms、consistency 6.4ms、v2 6.2ms、outputs 9.0ms、dashboard 12-32ms |
| 大响应 | 提案 538KB、library/web 703KB、控制台 212KB、导出 zip 6.7MB（缓存 45-58ms） |
| DSH 首查 | events/messages warming ≤30ms；stale 轮询 8-77ms |
| 静态/远程 | ETag 304（0B/7.8ms）；非回环 gzip |
| 验收反馈 | `--fast` 快速档 ~8min（完整 ~32min） |

## 4. 待人工确认

1. **E10c 功能缺口**需引擎负责人收敛 reason 出口（涉引擎版本）；修复前完整验收会保持
   1 个 FAIL，但不影响 App 性能指标。
2. 完整验收耗时仍以 fused_full_chain（20.5min）为主。
3. 质量 KPI：verified 22.1%、answer_ready=false 82%（口径合并与 E10c 同源，需一并梳理）。
