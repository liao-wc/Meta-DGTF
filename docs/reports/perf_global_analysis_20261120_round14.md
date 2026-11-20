# 全局性能分析与优化 · Round 14（2026-11-20 下午，App 2.15.86）

> 承接 Round 13。本轮对联网检索库响应做瘦身（默认去掉重复分组），并把
> 资料库冷启动解析移入启动预热。

## 1. 本轮定位

1. `/api/library/web` 响应 2MB：`groups` 与 `clusters` 是同一批分组的复制
   （clusters = groups + 父子挂接），当前前端在缺少 groups 时会用
   `groupHitsLocal(webHits)` 本地重建，因此 groups 可默认不下发。
2. 资料库首次打开要解析 800 条联网命中 + 300 份产物（~0.7s），可预热。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | `/api/library/web` 默认只返回 items/hits/clusters；`?groups=1` 兼容返回 groups | server.py | 响应 **2,047.8KB → 1,366.0KB（-33%）** |
| 2 | 启动预热追加资料库解析（web_hits_grouped / web_results / local_anchors） | server.py | 首次打开更快 |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 首查 | 稳态 |
|---|---|---|---|
| /api/library/web | 2,047.8KB / 48ms | 466.9ms | **37.7ms / 1,366.0KB** |
| /api/library/web?groups=1（兼容） | 2,047.8KB / 48ms | 52.8ms | 54.3ms / 2,047.8KB |
| /api/library/local | 6,301ms（历史） | 340.6ms | **7.0ms** |
| /api/dashboard | 637ms（历史） | 2,472.7ms（启动窗口） | **12.3ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 兼容性 | selftest 仍断言 items 列表；老调用方 `?groups=1` 可取回 groups |
| 版本 | 2.15.86，app_version_check 通过，实机 health 返回 2.15.86 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.86） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 49.7ms、run.json 17,533B、artifact 25,431B、app dry 32.9ms） |

## 5. 仍待优化（下一轮候选）

1. /api/library/web 仍有 1.37MB（hits + clusters 各一份命中记录）：可让 clusters
   只带索引/精简字段，前端按需从 hits 取。
2. 读数台首屏与预热并发（实测 2.47s 一次）：加预热完成事件或 warming 占位。
3. events 无快照时返回 warming 占位 + 后台建。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
