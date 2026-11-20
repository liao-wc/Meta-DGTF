# 全局性能分析与优化 · Round 8（2026-11-20 下午，App 2.15.79）

> 承接 Round 7。本轮对全站只读接口做了一轮扫描，修复 DSH 状态同步阻塞 10s、
> 资料库 6s/1s、读数台与 v2main/autonomy 聚合 0.5s 级慢接口。

## 1. 本轮扫描发现（优化前）

| 接口 | p50 |
|---|---|
| /api/dsh/app_state | **6,391ms** |
| /api/library/local | **6,301ms** |
| /api/library/web | **1,021ms**（2MB） |
| /api/agent/v2main/health | 649ms |
| /api/dashboard | 637ms（212KB） |
| /api/agent/v2main/cost | 567ms |
| /api/agent/v2main/history | 560ms |
| /api/autonomy/status | 470ms |
| /api/agent/git / fullchain / stats | 264-297ms |
| /api/llm/cost_dashboard | 223ms |
| /api/autonomy/goals | 73ms（1.4MB） |

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | DSH running 会话查询改「缓存+后台刷新」，不再同步 RPC | server.py | app_state 9.8s → **21/13ms** |
| 2 | DSH 未运行快速失败黑名单 30s → 180s（重试按钮仍清零） | server.py | 每 3 分钟才可能一次 10s 发现 |
| 3 | 资料库：local_anchors(316ms) / web_hits(389ms) / web_results(284ms) 加 mtime/TTL 缓存 | library.py | library/local 6.3s → **0.6s 首/11ms 稳态**；library/web 1.0s → **0.7s 首/48ms** |
| 4 | dashboard / v2main health·cost·history·stats / fullchain / autonomy status·goals / external validation 加 5-15s 只读缓存 | server.py | dashboard 637→162ms（首 2.5s 预热）；v2main health 649→7ms；autonomy status 470→7ms；fullchain 264→17ms |
| 5 | /api/agent/stats 5s 缓存；cost_dashboard TTL 2→10s | server.py | stats 250-281→毫秒；cost 223→16ms |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 首查 | 稳态 |
|---|---|---|---|
| /api/dsh/app_state | 6,391ms | 21.2ms | **13.1ms** |
| /api/library/local | 6,301ms | 590.9ms | **11.5ms** |
| /api/library/web | 1,021ms | 732.8ms | **48.0ms** |
| /api/dashboard | 637ms | 2,492ms（预热） | **161.9ms** |
| /api/agent/v2main/health | 649ms | 1,541ms | **7.0ms** |
| /api/agent/v2main/history | 560ms | 811ms | **17.0ms** |
| /api/autonomy/status | 470ms | 435.6ms | **7.0ms** |
| /api/agent/fullchain | 264ms | 269.9ms | **16.6ms** |
| /api/external/validation | 63ms | 57.3ms | **14.6ms** |
| /api/llm/cost_dashboard | 223ms | 28.2ms | **16.1ms** |

函数级：_dsh_running_ids 10.7s→1.2ms；_app_state_view 9.8s→4ms；
local_anchors 316→0ms、web_hits 389→0.7ms、web_results 284→0ms（缓存命中）。

## 4. 验证

| 项 | 结果 |
|---|---|
| app_full_check | ok=true，55 项，fails=[]（App 2.15.79） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 49.5ms、run.json 17,533B、artifact 25,431B、app dry 11.2ms） |
| 版本 | 2.15.79，app_version_check 通过，实机 health 返回 2.15.79 |
| 契约 | 只加缓存/异步化，响应字段不变 |

## 5. 仍待优化（下一轮候选）

1. /api/dashboard 稳态 162ms（212KB，含 DSH 会话聚合）：可拆分为首屏摘要 + 异步明细。
2. /api/library/web 响应 2MB（items+hits+groups+clusters 重复）：可裁剪或 gzip。
3. /api/dsh/current/status·events 在 DSH 未运行时仍会超时（>8s）：走统一 fastfail 短路。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
