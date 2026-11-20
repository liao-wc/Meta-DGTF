# 全局性能分析与优化 · Round 5（2026-11-20 下午，App 2.15.76）

> 承接 Round 1-4。本轮针对「Agent 面板一次并发 18 个请求」的慢接口做缓存与预热，
> 实测把 6 个重接口从 0.1-0.8s 降到稳态 6-10ms。

## 1. 起点（Round 4 后实测）

| 接口 | 优化前 p50 | 说明 |
|---|---|---|
| /api/schedule/pareto | 790ms | 每次读 120 个 packed.json |
| /api/consistency | 316ms | EML 状态 + 配对 A/B + 上下文追踪 |
| /api/schedule/v2 | 225ms | 每次读 6.6MB v2_events.jsonl |
| /api/outputs?limit=40 | 217ms | 目录签名 stat 1400+ 文件 + 逐条旁路关联 |
| /api/schedule/v2/online | 102ms | reconcile + summary |
| /api/dsh/proposals | 31ms | 538KB 响应（Round 4 已 -52%） |

## 2. 本轮改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | packed 聚合行按 (mtime,size) 缓存 + 15s 结果缓存 | server.py | pareto 790ms → 6.5ms 稳态 |
| 2 | EML 状态 10s / 配对 A/B 10s / 上下文追踪 5s 缓存 + 端点 15s 缓存 | server.py | consistency 316ms → 6.6ms |
| 3 | v2_events 解析按 (mtime,size) 缓存 + 端点 8s 缓存 | server.py | schedule/v2 225ms → 7.6ms |
| 4 | scan() 2s→5s TTL（目录签名单次 stat 175ms）+ 检索结果 10s 缓存 | outputs_index.py / server.py | outputs 217ms → 9.4ms |
| 5 | online reconcile+summary 8s 缓存 | server.py | 102ms → 6.8ms |
| 6 | 提案缓存「原文缓存 + 每次新 parse」替代深拷贝 | server.py | 列表 96ms → 34ms，且无共享可变对象风险 |
| 7 | 启动后台预热扩展：pareto / consistency / v2 事件 / 产物检索 / online | server.py | 首点不再等冷启动 |

## 3. 优化后读数（实机 HTTP，重启后稳态）

| 接口 | 前 | 后（p50 / p95） |
|---|---|---|
| /api/schedule/pareto | 790ms | **6.6 / 7.1ms** |
| /api/consistency | 316ms | **6.4 / 21.5ms** |
| /api/schedule/v2 | 225ms | **6.2 / 6.7ms** |
| /api/outputs?limit=40 | 217ms | **9.0 / 20.0ms** |
| /api/schedule/v2/online | 102ms | **6.8 / 28.7ms** |
| /api/dsh/proposals（538KB） | 31ms | **31.5 / 34.4ms**（受体积约束） |
| /api/status/sidebar | 11.3ms | 11.1 / 29.4ms |
| /api/health | 7.5ms | 16.0 / 25.6ms（探针随机触发） |

函数级（含冷启动）：pareto 753→31ms、consistency 704→40ms、v2 363→25ms、
outputs 190→18ms、EML 450→0ms、配对 A/B 78→0ms、上下文 34→0ms。

## 4. 验证

| 项 | 结果 |
|---|---|
| app_full_check | ok=true，55 项，fails=[]（App 2.15.76） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| 版本 | 2.15.76，app_version_check 通过 |
| 响应体 | 各接口字段不变（只加缓存，不改契约） |

## 5. 仍待优化（下一轮候选）

1. /api/dsh/chats p95 6.6s（DSH RPC 阻塞）、/api/dsh/artifacts p95 550ms：需异步/缓存。
2. /api/outputs 冷启动全量重扫仍可能 ~1s（产物集合变化时）；可做增量索引。
3. /api/health 探针仍同步（1.2s 超时）；可评估异步刷新。
4. 质量 KPI（verified 22.1% / answer_ready=false 82%）与验收 9 个 SKIP。
