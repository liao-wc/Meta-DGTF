# App 长跑稳定性 soak · Round 37（2026-11-20 夜间，App 2.15.99）

> 单次延迟门只看「一次请求快不快」，看不出持续轮询下的内存/线程/延迟漂移。
> 本轮新增 60s soak 判据：模拟面板真实轮询 12 个代表接口，记录 p50/p95/max、
> 错误数、App 进程 RSS 与线程数变化。

## 1. 新增 `scripts/app_soak_check.py`

| 项 | 说明 |
|---|---|
| 负载 | 12 个代表接口轮询（含 5 个大响应），约 10 req/s，默认 60s |
| 判据 | 错误数=0、全局 p95 ≤400ms、RSS 增长 ≤80MB、线程增长 ≤30 |
| App 未运行 | SKIP、exit 0（不判红） |
| 证据 | `--json-out docs/app_soak_latest.json`（含每接口分位与 RSS 采样） |

## 2. 实测结果（60s / 597 请求）

| 接口 | n | mean | p95 | max | err |
|---|---|---|---|---|---|
| /api/health | 50 | 19.2ms | 59.5ms | 97.3ms | 0 |
| /api/status/sidebar | 50 | 57.0ms | 243.4ms | 664.0ms | 0 |
| /api/dashboard | 50 | 53.0ms | 325.7ms | 536.2ms | 0 |
| /api/schedule/pareto | 50 | 20.1ms | 52.8ms | 81.7ms | 0 |
| /api/consistency | 50 | 46.9ms | 353.3ms | 617.0ms | 0 |
| /api/outputs?limit=40 | 50 | 50.2ms | 251.8ms | 326.8ms | 0 |
| /api/dsh/proposals | 50 | 81.3ms | 342.3ms | 392.2ms | 0 |
| /api/library/web | 50 | 55.4ms | 189.8ms | 358.9ms | 0 |
| /api/config | 50 | 22.8ms | 35.5ms | 286.8ms | 0 |
| /api/agent/v2main/health | 49 | 18.7ms | 29.2ms | 68.4ms | 0 |
| /api/agent/eml | 49 | 18.6ms | 35.1ms | 77.9ms | 0 |
| /api/chats | 49 | 26.2ms | 32.3ms | 330.3ms | 0 |

**全局 p95 147.4ms，错误 0，RSS 452.8→458.0MB（+5.1MB），线程 26→26 → APP SOAK PASS**

## 3. 结论

1. 持续 10 req/s、含 ~1.5MB/s 大响应流量下**零错误**，p95 147ms 仍远低于 400ms 预算。
2. 60s 内 RSS 仅 +5.1MB、线程数完全稳定：无泄漏迹象。
3. 大响应接口（sidebar/dashboard/consistency）在持续负载下 p95 升到 240-350ms，
   主要来自 TLS 传输与线程并发（payload 数百 KB），单次请求仍为毫秒级。

## 4. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 35.4ms） |
| audit_snapshot_numbers | 23/23 |
| 系统检查 | ok=true，26 项，fails=[] |
| 验收证据 | Round 36 的 PASS 49 / SKIP 1 / FAIL 0（50 步，App 2.15.99） |
| 版本 | App 2.15.99（本轮只加判据脚本，未动运行时） |

## 5. 后续

1. soak 可延长到 10-30min 做夜间稳定性判据（当前 60s 用于日常回归）。
2. 大响应接口若继续膨胀，可考虑二进制/分块或增量接口；当前体积已在预算内。
