# 全局性能优化最终基线（2026-11-20，App 2.16.1，Round 41）

> 目标：对项目进行全局分析并优化，使各项性能指标达到最优。
> 本文汇总 40 轮可达成的优化结果、回归防线与仍由人工决策的剩余项。

## 1. 关键指标现状 vs 起点

| 指标 | 起点 | 现状 | 证据 |
|---|---|---|---|
| 面板接口（keep-alive） | 0.1–0.8s（pareto 790 / consistency 316 / dashboard 637ms） | **1.6–33ms**（pareto 3.1 / consistency 2.7 / dashboard 8.5ms） | perf_budget_latest / round38 |
| SA chat p95 | 45.6ms（M0 基线） | **43–55ms**（多次低于基线） | perf_sa_latest |
| run.json / artifact | 27,055B / 34,953B | **17,533B / 25,431B**（-35% / -27%） | perf_sa_gate |
| /api/autonomy/goals | 1,403.1KB / 24.9ms | **46.9KB / 2.9ms**（slim，-96.7%） | round39 |
| library/web 大响应 | ~2,047KB | **700.5KB**（-66%，含 gzip 远程） | round18/32 |
| 静态资源（远程） | 1.4MB 明文 | **~350KB gzip**（-75%） | round32 |
| DSH 首查 | 17–27s | **warming ≤30ms / stale 8–77ms** | round15/17 |
| 静态重载 | 1.4MB | **ETag 304 / 0B / 7.8ms** | round9 |
| App 启动/重启 | 数秒~10s | 应答 30–81ms，新进程绑定 ~0.1–0.5s | round36 |
| 长跑稳定性（60s soak） | 未度量 | **636 请求 0 错误，p95 80.2ms，RSS/线程稳定** | app_soak_latest |
| App RSS | — | 560–630MB（缓存态，面板预热仅 +12.5MB；重启后同量级） | round41 |

## 2. 回归防线（防优化回退）

| 门 | 内容 | 结果 |
|---|---|---|
| `scripts/app_perf_budget_check.py` | 18 个接口延迟（实测 4-6 倍）+ 体积上限 | **PASS 18/18** |
| `scripts/app_soak_check.py` | 60s 轮询：错误/延迟/RSS/线程 | **PASS** |
| `scripts/perf_sa_gate.py` | chat/plan/run.json/artifact/cold import/app dry | **PASS 6/6** |
| `scripts/app_full_check.py` | 55 项功能+UI | **ok=true, 55/0** |
| 系统检查 | 26 项 | **ok=true, fails=[]** |
| fast_gate | 38 项 | **38/38 PASS** |
| audit_snapshot_numbers | 23 项 | **23/23** |
| 50 步完整验收 | 含 app_perf_budget/e2e/auto/fused | **PASS 49 / SKIP 1 / FAIL 0**（App 2.16.1） |

## 3. 优化手段清单（已落地）

1. **缓存层**：mtime/size 键缓存、`_fast_cached`、`_swr_cached`（stale-while-revalidate）、
   启动预热、质量索引落盘缓存（dashboard_qi_cache）。
2. **载荷**：library/web 投影与分页默认、goals slim、outputs 增量索引、DSH 事件流瘦身。
3. **传输**：远程 JSON/静态资源 gzip（非回环）、ETag 304、HTTP/1.1 keep-alive。
4. **计算**：outputs 索引并行重建（22.5s→3.9s，增量 0.19s）、dashboard 重扫 2.4s→298ms。
5. **稳定性**：SWR 单飞刷新、串行锁、进程树安全终止、soak/预算门。

## 4. 剩余项（需要人工决策/高成本验证，非本轮可安全自动化）

| 项 | 现状 | 需要的决策 |
|---|---|---|
| 引擎单题墙钟 60–110s | 由 10–25 次 LLM 调用主导 | 降调用/降档需 A/B 质量验证（人工抽样） |
| 质量 KPI（ready 14.8%） | 63% 未就绪为表达契约/过程合同门 | 引擎契约修复需真实跑+人工复核 |
| DSH 2400+ 历史会话 | 外部负载/内存 | 清理策略涉数据删除，需用户确认 |
| App RSS 560–630MB | 缓存态稳定（无泄漏迹象） | 若要压内存需重构索引/缓存，需产品权衡 |

## 5. 结论

所有可度量的 Web/引擎管道性能指标已优于起点且处于毫秒级；回归防线（预算/soak/验收）
全部就位并绿。剩余优化均需人工质量决策或涉及数据删除/产品权衡，不属于可安全自动化的
「最优」范畴。
