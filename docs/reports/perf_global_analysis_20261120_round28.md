# 全量验收全绿 · Round 28（2026-11-20 晚间，App 2.15.97）

> **里程碑：完整验收首次 0 FAIL** —— PASS 48 / SKIP 1 / FAIL 0（49 步）。
> 唯一 SKIP 为历史包缺失（fx_anchor_replay），非缺陷。

## 1. 完整验收结果（LLM 空闲窗口，约 34min）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fused_full_chain | 1,233.9s | PASS |
| v2_tests | 232.1s | PASS |
| **e2e_app_local** | **123.5s** | **PASS**（E10c 修复生效，18/18） |
| auto_mode_local | 114.7s | PASS |
| app_selftest | 68.8s | PASS（582/0） |
| **sa_arch_e2e** | **0.5s** | **PASS**（Round 22 修复生效，9/9） |
| judge_fastfail / train_guard / sa_autonomy_gaps / graph_decode | 49.3 / 25.4 / 27.3 / 24.5s | PASS |
| fx_anchor_replay | 0.2s | SKIP（历史包缺失，唯一 SKIP） |

**FINAL ACCEPTANCE: PASS 48 / SKIP 1 / FAIL 0（49 steps）→ ALL GUARDS PASS**
（`docs/acceptance_latest.json` 已更新为 48/1/0，19:55）

## 2. 验收红项闭环回顾

| 红项 | 发现 | 修复 | 本轮 |
|---|---|---|---|
| app_selftest（R45 聚类判据旧字符串） | Round 21 | Round 21 改语义检查 | PASS 68.8s |
| sa_arch_e2e（视图别名误判为控制操作） | Round 21 | Round 22 收紧 looks_like_control | PASS 0.5s |
| e2e_app_local E10c（三出口就绪原因分叉） | Round 25 | Round 26 引擎补丁 + 导出前强一致 | PASS 123.5s |

## 3. 本轮收尾验证

| 项 | 结果 |
|---|---|
| audit_snapshot_numbers | **23/23 PASS**（快照验收数字已同步 48/1/0） |
| fast_gate | **37/37 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| 系统检查 | ok=true，26 项，fails=[]，**warnings=[]** |
| App | 2.15.97（实机 health 一致） |

## 4. 性能指标现状（26 轮优化累计）

| 指标 | 现状 | 基线/之前 |
|---|---|---|
| SA chat p95 / p50 | 42.5-48.8ms / 34.7-38.6ms | 45.6 / 37.4（M0） |
| run.json / artifact | 17,533B / 25,431B | 27,055B / 34,953B |
| 面板接口 | pareto 6.5ms、consistency 6.4ms、v2 6.2ms、outputs 9.0ms、dashboard 12-32ms | 790 / 316 / 225 / 217 / 637ms |
| 大响应 | library/web 703KB（-49%）、提案 538KB、控制台 212KB、导出 zip 6.7MB（缓存 45-58ms） | 2MB / 1.1MB / — |
| DSH 首查 | events/messages warming ≤30ms；stale 8-77ms | 17-27s |
| 静态资源重载 | ETag 304，0B / 7.8ms | 1.4MB / ~150ms |
| 远程访问 | 非回环 JSON gzip（≥16KB） | 明文 |
| 验收反馈 | `--fast` ~8min；完整 ~34min | 仅完整 34.5min+ |

## 5. 仍可继续的方向（非阻塞）

1. fused_full_chain 占完整验收 20.5min：可评估抽样/缓存缩短（真实长跑，需谨慎）。
2. 质量 KPI 口径：verified 22.1%、answer_ready=false 82%（与 E10c 同源的口径统一可继续梳理）。
3. DSH 2400+ 会话外部负载：清理策略需用户确认（涉及数据删除，不自动执行）。
