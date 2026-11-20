# 全局性能分析与优化 · Round 18（2026-11-20 下午，App 2.15.90）

> 承接 Round 17。本轮把 `/api/library/web` 的 clusters 改为「hits 下标引用」，
> 响应 1.37MB → 0.70MB（-49%）。

## 1. 本轮定位

- `/api/library/web` 的 `hits`（800 条完整命中）与 `clusters`（127 组，组内又带
  完整命中对象）各带一份长 claim 文本 ⇒ 1.37MB；clusters 与 hits 内容重复。
- 前端渲染只需命中对象本身字段（claim/url/kind/tier/ts/query），clusters 组内
  命中完全可以引用 hits 下标。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 同一次快照内构建 hits/groups/clusters（group_hits 直接引用 hits 的 dict 对象） | server.py | 引用下标可按 id 稳定映射，避免两读之间文件变化导致重复膨胀 |
| 2 | clusters.items 默认改为 hits 下标 + `cluster_items: "refs"`；`?cluster_full=1` 返回完整对象 | server.py | 响应 **1,366KB → 703KB（-49%）** |
| 3 | 前端 `resolveClusterItems()` 递归把下标解析回命中对象 | static/app.js | 渲染行为不变 |

## 3. 优化后读数（实机 HTTP）

| 请求 | 前 | 后 |
|---|---|---|
| /api/library/web（默认） | 1,366.0KB / 37.7ms | **703.0KB / 29-549ms（首查冷）** |
| /api/library/web?cluster_full=1 | — | 1,366.0KB / 29.3ms |
| /api/library/web?groups=1&cluster_full=1 | 2,047.8KB | 2,047.8KB（兼容） |

## 4. 验证

| 项 | 结果 |
|---|---|
| 引用完整性 | hits=800、clusters=127、refs=refs；下标均可解析 |
| 前端 | resolveClusterItems 递归处理 children；App 全检的 UI 自动化加载真实页面验证 |
| 版本 | 2.15.90，app_version_check 通过，实机 health 返回 2.15.90 |
| app_full_check | ok=true，55 项，fails=[]（含 UI 自动化加载真实页面通过，App 2.15.90） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 43.0ms、run.json 17,533B、artifact 25,431B、app dry 31.9ms） |

## 5. 仍待优化（下一轮候选）

1. `hits` 800 条长 claim 仍是响应主体（~680KB）：可评估按需分页（limit）或 claim 截断 + 详情展开。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP（需人工/双盲确认口径）。
