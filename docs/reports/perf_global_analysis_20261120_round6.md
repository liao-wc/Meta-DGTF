# 全局性能分析与优化 · Round 6（2026-11-20 下午，App 2.15.77）

> 承接 Round 5。本轮处理「DSH 首查阻塞 8-11s」与面板小接口，全部为读路径
> 异步化/缓存，不改接口契约。

## 1. 本轮定位

1. `/api/dsh/chats` 首次调用 **10.7s**：`_conv_list` 同步调 `_dsh_current_asof()`，
   冷启动触发 DSH web base 发现（探测 40 个端口 + RPC，实测 8-11s），只为过滤
   `start_seq > as_of+5` 的陈旧会话。
2. `/api/dsh/sessions` 38ms（跨进程 DSH RPC）、`/api/agent/tasks` 28ms、
   `/api/agent/results` 30ms：面板每次加载都重新读/ RPC。
3. `/api/dsh/artifacts` 偶发 550ms（2s 缓存过期时重扫）。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 会话列表改用非阻塞 `_dsh_asof_cheap()`：有缓存即用、冷启动返回 0 并后台预热 | server.py | /api/dsh/chats 首查 **10,699ms → 131ms** |
| 2 | App 启动预热线程追加 `_dsh_current_asof()`（DSH 发现移出请求路径） | server.py | 后续请求不再触发 8-11s 发现 |
| 3 | `/api/agent/tasks`、`/api/agent/results`、`/api/dsh/sessions` 3s 展示缓存 | server.py | 38→17ms、28→16ms、30→21ms |
| 4 | 新增任务 POST 主动失效 tasks 缓存 | server.py | 提交后立即可见 |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 后 首查 | 后 稳态 p50/p95 |
|---|---|---|---|
| /api/dsh/chats | 10,699ms 首查 | **131ms** | 19.1 / 66.7ms |
| /api/dsh/sessions | 38ms | 66ms | 17.4 / 35.7ms |
| /api/agent/tasks | 28ms | 40ms | 16.0 / 22.5ms |
| /api/agent/results | 30ms | 16ms | 20.9 / 31.5ms |
| /api/dsh/artifacts | p95 550ms | 237ms | 20.1 / 30.7ms |

函数级：`_conv_list` 首次 **11,341ms → 66ms**（二次 46ms）。

## 4. 验证

| 项 | 结果 |
|---|---|
| app_full_check | ok=true，55 项，fails=[]（App 2.15.77） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 53.2ms、run.json 17,533B、artifact 25,431B、app dry 19.9ms） |
| 版本 | 2.15.77，app_version_check 通过，实机 health 返回 2.15.77 |
| 契约 | 响应字段不变；as_of 过滤在后台拿到值后生效（语义不回退） |

## 5. 仍待优化（下一轮候选）

1. `/api/outputs` 冷启动全量重扫仍可能 ~1s（产物集合变化时）：增量索引。
2. `/api/health` 探针同步（1.2s 超时）：异步刷新评估。
3. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
