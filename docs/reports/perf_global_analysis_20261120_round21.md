# 全局性能分析与优化 · Round 21（2026-11-20 下午，App 2.15.93）

> 本轮做了一次**全量验收回归**（49 步，2,070s），验证前 20 轮改动，并修复验收暴露的
> R45 自检适配问题。

## 1. 全量验收结果（final_acceptance，默认模式）

**PASS 44 / SKIP 3 / FAIL 2**，耗时 2,070s（34.5min）

| 类别 | 步骤 | 耗时 |
|---|---|---|
| 最慢 | fused_full_chain（真实融合跑） | **1,232s** |
| | v2_tests | 261s |
| | sa_autonomy_gaps | 45s |
| | train_guard | 50s |
| | judge_fastfail | 49s |
| FAIL | app_selftest | 71s（已修复，复跑 PASS 582/0） |
| FAIL | sa_arch_e2e | 0.3s（dispatch 未产出 publication/11 层，功能/集成问题） |
| SKIP | fx_anchor_replay / auto_mode_local / e2e_app_local | 历史包缺失 / 本地服务不可达 |

## 2. 修复项（本轮）

| # | 问题 | 修复 | 验证 |
|---|---|---|---|
| 1 | 第十八轮 clusters 引用化后，app_selftest R45 判据仍按旧源码字符串匹配 | 改为语义检查：`cluster_groups` 定义 + 服务端调用 + 响应含 `clusters` | `app_selftest_gate.py` → **PASS 582 / FAIL 0** |
| 2 | 快照 App 自测数字仍为旧值 574/0 | 更新为 **582 / 0** | audit_snapshot_numbers **23/23 PASS** |

## 3. 遗留问题（需功能/人工处理，非本轮性能改动引入）

1. **sa_arch_e2e FAIL**：dry_run dispatch 后 `/api/super_agent/unified/status?run_id=` 只拿到
   digest/空 arch（无 11 层、无 publication、无 run 目录），签署步亦失败。该步骤以往因
   服务不在线记 SKIP，首次实际执行即暴露；已记录待功能修复。
2. **验收耗时 34.5min 中 fused_full_chain 占 20.5min**：真实融合跑受本地 LLM 负载影响；
   可评估抽样/缓存策略以缩短反馈时间（下一轮候选）。

## 4. 前 20 轮性能成果基线（仍有效）

| 指标 | 结果 |
|---|---|
| SA chat p95 / p50 | 42.5-44.2ms / 34.7-37.9ms（M0 基线 45.6 / 37.4） |
| run.json / artifact | 17,533B / 25,431B |
| App 面板接口 | pareto 6.5ms、consistency 6.4ms、v2 6.2ms、outputs 9.0ms、dashboard 12-22ms |
| 大响应 | 提案 538KB、library/web 703KB、控制台 212KB、导出 zip 6.7MB（缓存 45-58ms） |
| DSH 首查阻塞 | events / messages 均为 warming ≤30ms；stale 轮询 8-77ms |
| 静态资源重载 | ETag 304 / 7.8ms / 0B |
| 远程访问 | 非回环 JSON gzip（≥16KB），本机零开销 |

## 5. 验证

| 项 | 结果 |
|---|---|
| app_selftest | PASS 582 / FAIL 0 |
| audit_snapshot_numbers | **23/23 PASS** |
| 版本 | 2.15.93，app_version_check 通过 |
| app_full_check / 系统检查 / fast_gate / perf gate | 见本轮收尾 |
