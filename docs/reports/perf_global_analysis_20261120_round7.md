# 全局性能分析与优化 · Round 7（2026-11-20 下午，App 2.15.78）

> 承接 Round 6。本轮处理产物索引：签名变化时全量重解析（实测 22.5s）与
> mock 回收同步阻塞（758ms），改为增量合并 + 后台回收。

## 1. 本轮定位

1. 产物库已有 **4167 条记录**；`_dir_signature()` 变化（新产物写入）后 `scan()`
   全量重解析，实测 **22.5s**；只有签名一致时才走落盘缓存。
2. `/api/outputs`、`/api/config` 同步调用 `oi.reap_mock()`（遍历 472 个 run.json
   + 1400 个 md，冷启 **758ms**），首屏被维护动作堵住。
3. 增量路径重复 stat 两遍（签名一次、合并一次，4167 文件约 250ms/遍）。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 签名变化时按「文件名+mtime」与落盘记录增量合并，只解析新增/改动文件 | outputs_index.py | 22,538ms → **190-212ms** |
| 2 | 全量重建（落盘缓存缺失/首次）改 8 线程并行解析 | outputs_index.py | 22,538ms → **3,914ms** |
| 3 | 一次 stat 同时产出文件清单/签名/mtime 表 | outputs_index.py | 增量 319ms → 190ms |
| 4 | scan() TTL 10s | outputs_index.py | 面板轮询近零开销 |
| 5 | mock 回收改后台线程，/api/outputs 与 /api/config 不再阻塞 | outputs_index.py / server.py | 首屏 1186ms → **40ms** |

## 3. 优化后读数

| 指标 | 前 | 后 |
|---|---|---|
| 产物索引全量重建 | 22,538ms | **3,914ms**（首次/缓存缺失） |
| 新产物出现后的重建 | 22,538ms | **190-212ms** |
| 无变化 scan | 命中 TTL | **0ms** |
| /api/outputs 首屏 | 1,186ms | **40.3ms** |
| /api/outputs 稳态 | 24ms | **13.1 / 13.7ms** |
| /api/config 首屏 | ~759ms（reap 同步） | **18.6ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 索引正确性 | 4167 条记录；search 300 条、stats/facets 正常 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.78） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 **41.8ms**、run.json 17,533B、artifact 25,431B、app dry 32.8ms） |
| 版本 | 2.15.78，app_version_check 通过 |

## 5. 仍待优化（下一轮候选）

1. `/api/health` 探针同步（1.2s 超时）：异步刷新评估。
2. `/api/agent/knowledge` 730KB 响应：字段裁剪或 gzip（需 UI 约定）。
3. 产物索引全量重建 3.9s 仍可进一步并行/分段。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
