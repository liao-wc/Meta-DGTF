# 全局性能分析与优化 · Round 24（2026-11-20 傍晚，App 2.15.95 → 2.15.96）

> 注：本轮收尾时另一路自动化（GUARD BINDING）并发发布了 App 2.15.96，
> 工作区版本以 2.15.96 为准；本轮的 ` --fast` 快速档改动与验证证据不受影响。

> 本轮为验收增加「快速档」：跳过真实引擎长跑步骤，把常规回归从 ~35min 降到 ~8min。

## 1. 问题

- 完整验收 49 步中，`fused_full_chain`（Round 21 实测 1,232s）与 `e2e_app_local` /
  `auto_mode_local`（本地 LLM 排队时单步 10min+）占用绝大部分时间。
- Round 23 第二次完整验收因 `e2e_app_local` 等 LLM 而超时中止。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | `final_acceptance.py --fast`：跳过 `fused_full_chain` / `e2e_app_local` / `auto_mode_local`，记 SKIP 并注明原因 | scripts/final_acceptance.py | 步骤耗时合计 **~468s（≈8min） vs 完整 ≥2,070s（34.5min+）** |
| 2 | 快速档**不写** `docs/acceptance_latest.json`（避免带 SKIP 的快速跑覆盖官方证据、污染快照数字/发布门禁） | scripts/final_acceptance.py | acceptance_latest 保持 40/9/0 不变 |

## 3. 快速档实跑结果（PASS 45 / SKIP 4 / FAIL 0）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| v2_tests | 188.5s | PASS |
| app_selftest | 71.2s | PASS（Round 21 红项已修） |
| judge_fastfail | 39.2s | PASS |
| fast_gate | 34.6s | PASS |
| sa_autonomy_gaps | 26.7s | PASS |
| train_guard | 18.7s | PASS |
| generate_batch / sa_arch_e2e / 其余 | — | PASS（**sa_arch_e2e 0.5s PASS**，Round 22 红项已修） |
| SKIP | — | fx_anchor_replay（历史包缺失）+ 3 个 --fast 长跑 |

结论：**former 两个红项在完整档语境下均已 PASS，快速档 FAIL 0**。

## 4. 验证

| 项 | 结果 |
|---|---|
| app_full_check | ok=true，55 项，fails=[]（App 2.15.95） |
| 系统检查 | ok=true，26 项，fails=[]，**warnings=[]** |
| fast_gate | **37/37 PASS**，文件完整性 0 bad |
| perf_sa_gate | PASS 6/6（chat p95 **42.5ms**、plan p95 0.01ms、run.json 17,533B、artifact 25,431B、cold import 110ms、app dry 33.5ms） |
| 证据隔离 | docs/acceptance_latest.json 保持 40/9/0（13:54）未被快速跑覆盖 |

## 5. 使用方式

```bash
python scripts/final_acceptance.py --fast          # 日常快速回归（~8min，不写官方证据）
python scripts/final_acceptance.py                 # 完整验收（需本地 LLM 空闲，~35min+）
python scripts/final_acceptance.py --skip-service  # 快速回归（与 --fast 互补）
```

## 6. 仍待优化

1. 完整档在 LLM 忙碌时仍不可控：可让服务型长跑步骤检测「LLM 队列忙」后自动 SKIP。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%（需人工/双盲确认口径）。
