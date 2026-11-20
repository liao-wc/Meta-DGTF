# 性能预算纳入验收 · Round 30（2026-11-20 晚间，App 2.15.97）

> Round 29 新增的 `app_perf_budget` 已成为验收第 2 步：性能不退化进入官方验收证据链。

## 1. 改动

| # | 文件 | 改动 |
|---|---|---|
| 1 | scripts/final_acceptance.py | STEPS 新增 `app_perf_budget`（POLICY_SERVICE）；App 未运行时脚本内部打印 SKIP、exit 0，验收按三态记 SKIP（不假绿） |

验收步数：**49 → 50**（--with-service 时 51）。

## 2. 快速档实测（含新步骤）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fast_gate | 47.2s | PASS |
| **app_perf_budget** | **1.0s** | **PASS**（12 项接口全部在预算内） |
| v2_tests | 264.1s | PASS |
| app_selftest | 83.4s | PASS |
| 其余快速档步骤 | — | PASS |
| fused_full_chain / auto_mode_local / e2e_app_local / fx_anchor_replay | — | SKIP（--fast 或历史包缺失） |

**FINAL ACCEPTANCE: PASS 46 / SKIP 4 / FAIL 0（50 steps）→ ALL GUARDS PASS**

完整验收（LLM 空闲时）预期：**PASS 49 / SKIP 1 / FAIL 0（50 steps）**。

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS**（含 app_perf_budget） |
| app_full_check | ok=true，55 项，fails=[] |
| 系统检查 | ok=true，26 项，fails=[]，**warnings=[]** |
| perf_sa_gate | PASS 6/6 |
| audit_snapshot_numbers | 23/23 |
| 文件完整性 | INTEGRITY OK |
| 版本 | App 2.15.97（本轮只改验收编排，未动 App 运行时） |

## 4. 现在验收里包含的性能证据

| 层 | 检查 |
|---|---|
| fast_gate | `app_perf_budget`（12 个真实 HTTP 接口延迟预算） |
| 验收步骤 | `app_perf_budget`（独立第 2 步，含逐项 PASS/FAIL 输出） |
| 引擎侧 | perf_sa_gate（chat p95 / plan / run.json / artifact / cold import / app dry） |
| UI 侧 | 手动 `app_performance_ux_check.py`（首屏 DOM/load、浏览器内 API；非验收步骤） |

## 5. 后续

1. LLM 空闲窗口复跑完整验收，把 48/1/0（49 步）刷新为 49/1/0（50 步）。
2. 预算余量较大（7-25 倍），后续可按实测收紧，逐步逼近「最优」。
