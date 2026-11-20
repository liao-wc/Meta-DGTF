# App 接口性能预算门 · Round 29（2026-11-20 晚间，App 2.15.97）

> 26 轮优化把面板接口从 0.1-0.8s 降到毫秒级，但此前**没有任何门禁能拦住回退**。
> 本轮新增真实 HTTP 接口延迟预算门，并纳入 fast_gate（第 38 项检查）。

## 1. 新增 `scripts/app_perf_budget_check.py`

| 项 | 说明 |
|---|---|
| 方法 | 直连 App（https://127.0.0.1:8765，读 .access_token），每接口 2 次取较小值 |
| 预算 | 取 2026-11-20 实测的 3-10 倍，只拦「数量级回归」：health 150ms、sidebar 200ms、pareto 200ms、consistency 250ms、v2 200ms、outputs 250ms、dashboard 300ms、proposals 350ms、library/web 400ms、library/local 200ms、git/status 200ms、config 200ms |
| App 未运行 | 打印 SKIP、exit 0（没跑，不判红；pre-commit 钩子不会因 App 停机卡住） |
| 证据 | `--json-out docs/app_perf_budget_latest.json` |

## 2. 实测（本轮）

| 接口 | 实测 | 预算 |
|---|---|---|
| /api/health | 6.5ms | 150ms |
| /api/status/sidebar | 16.7ms | 200ms |
| /api/schedule/pareto | 18.1ms | 200ms |
| /api/consistency | 22.1ms | 250ms |
| /api/schedule/v2 | 29.6ms | 200ms |
| /api/outputs?limit=40 | 10.5ms | 250ms |
| /api/dashboard | 10.8ms | 300ms |
| /api/dsh/proposals（538KB） | 16.0ms | 350ms |
| /api/library/web（700KB） | 32.1ms | 400ms |
| /api/library/local | 8.7ms | 200ms |
| /api/git/status | 8.0ms | 200ms |
| /api/config | 16.9ms | 200ms |

**APP PERF BUDGET: PASS（12 项，失败 0）**——全部低于预算 7-25 倍。

## 3. 集成与门禁

| # | 改动 | 结果 |
|---|---|---|
| 1 | fast_gate 新增 `app_perf_budget` 检查（第 38 项） | fast_gate **38/38 PASS** |
| 2 | `tests_acceptance_semantics` A5f 清单 37→38（含 app_perf_budget，防静默丢失） | PASS |
| 3 | README / 项目状态快照 fast_gate 数字 37→38 同步 | audit_snapshot_numbers **23/23** |

## 4. UI 性能补充读数（本轮顺带启用 live_browser 测量）

| 指标 | 实测 |
|---|---|
| 首屏 DOMContentLoaded / load | **207ms / 223ms** |
| 浏览器内 /api/health / closed_loop.state / DSH events | 10 / 23 / 52ms |
| 打开 SA 配置面板 | 419ms（含测试探针 300ms 轮询粒度，非纯面板耗时） |
| 首屏恢复（输入框/无残留面板） | OK |

## 5. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| perf_sa_gate | PASS 6/6 |
| audit_snapshot_numbers | 23/23 |
| 版本 | App 2.15.97（本轮只改门禁/脚本，未动 App 运行时） |

## 6. 后续

1. 预算余量较大（7-25 倍），以后可按实测逐步收紧；当前目标是拦回退而非压极限。
2. 可把 `app_perf_budget` 纳入验收快照，让「性能不退化」成为发布证据的一部分。
