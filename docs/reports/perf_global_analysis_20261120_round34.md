# 性能预算收紧 + 覆盖扩展 · Round 34（2026-11-20 晚间，App 2.15.99）

> Round 29/30 的性能预算门余量 7-25 倍；本轮收紧到 4-6 倍，并把 Round 33 SWR
> 转快的 6 个接口纳入，同时新增响应体积上限（防 payload 膨胀回归）。

## 1. 预算/体积门更新

| 项 | 前 | 后 |
|---|---|---|
| 接口数 | 12 | **18**（+v2main health/history、eml、fullchain history、backends、chats） |
| 延迟预算 | 实测 3-10 倍 | **实测 4-6 倍**（如 pareto 200→90ms、library/web 400→160ms） |
| 采样 | 2 次取小 | **3 次取小**（抗偶发抖动） |
| 体积上限 | 无 | **有**（console 400KB、proposals 900KB、library/web 1200KB、chats 128KB 等） |

## 2. 实测（18 项全 PASS）

| 接口 | 实测 | 预算 | 体积 | 上限 |
|---|---|---|---|---|
| /api/health | 10.9ms | 60ms | 7.6KB | 64KB |
| /api/status/sidebar | 10.7ms | 80ms | 8.9KB | 64KB |
| /api/schedule/pareto | 28.6ms | 90ms | 2.3KB | 64KB |
| /api/consistency | 20.3ms | 120ms | 6.0KB | 64KB |
| /api/schedule/v2 | 8.8ms | 120ms | 7.1KB | 64KB |
| /api/outputs?limit=40 | 14.3ms | 80ms | 168.9KB | 320KB |
| /api/dashboard | 14.5ms | 80ms | 225.5KB | 400KB |
| /api/dsh/proposals | 23.4ms | 100ms | 538.1KB | 900KB |
| /api/library/web | 23.0ms | 160ms | 700.5KB | 1200KB |
| /api/library/local | 13.2ms | 60ms | 1.4KB | 64KB |
| /api/git/status | 7.0ms | 60ms | 0.4KB | 64KB |
| /api/config | 6.2ms | 80ms | 0.4KB | 64KB |
| /api/agent/v2main/health | 8.0ms | 150ms | 0.4KB | 64KB |
| /api/agent/v2main/history | 11.0ms | 180ms | 23.8KB | 64KB |
| /api/agent/eml | 14.4ms | 120ms | 2.5KB | 64KB |
| /api/agent/fullchain/history | 16.1ms | 150ms | 0.8KB | 64KB |
| /api/agent/backends | 15.6ms | 150ms | 1.4KB | 64KB |
| /api/chats | 17.3ms | 200ms | 41.6KB | 128KB |

**APP PERF BUDGET: PASS（18 项，失败 0）**

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS**（app_perf_budget 用新预算通过） |
| app_full_check | ok=true，55 项，fails=[] |
| 系统检查 | ok=true，26 项，fails=[]；warning 为并发重启/自动化/证据时间戳（非功能失败） |
| perf_sa_gate | PASS 6/6（app dry p95 35.1ms） |
| audit_snapshot_numbers | 23/23 |
| 验收证据 | 保持 Round 31 的 PASS 49 / SKIP 1 / FAIL 0（50 步；新预算自动随 fast_gate 步骤生效） |
| 版本 | App 2.15.99（本轮只改门禁脚本，未动 App 运行时） |

## 4. 后续

1. 预算继续收紧的空间有限（已贴近 4-6 倍）；若追求更严，可改为「p95 而非 min」口径并
   在低负载窗口运行，但会引入抖动误报。
2. 质量 KPI 口径（verified 22.1% / answer_ready=false 82%）仍需人工确认。
