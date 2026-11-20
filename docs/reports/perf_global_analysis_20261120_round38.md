# 小接口缓存补齐 + soak 澄清 · Round 38（2026-11-20 夜间，App 2.16.0）

> keep-alive 复测 29 个接口：全部 ≤33ms。另补齐 3 个「体量小但每次重算」的接口；
> 并澄清 Round 37 soak p95 偏高的真正来源（soak 客户端每请求新建 TLS 连接）。

## 1. keep-alive 复测（浏览器真实形态）

| 接口 | 体积 | min 延迟 |
|---|---|---|
| /api/autonomy/goals | 1,403.1KB | 33.3ms（传输主导） |
| /api/agent/sa_skills | 13.4KB | 30.4ms（**本轮修复**） |
| /api/agent/improvement_actions | 14.1KB | 23.6ms（**本轮修复**） |
| /api/dsh/proposals | 538.1KB | 15.7ms |
| /api/library/web | 700.5KB | 15.5ms |
| /api/agent/closed_loop/state | 98.8KB | 15.0ms |
| /api/agent/learning | 6.0KB | 14.8ms（**本轮修复**） |
| /api/dashboard | 227.1KB | 8.5ms |
| 其余 21 个接口 | — | ≤9.3ms |

**结论**：浏览器形态下无 >33ms 接口；Round 37 soak 的 p95 147ms 来自「每请求新建
TLS 连接」（urllib 无连接复用），不代表 UI 实际体验。

## 2. 本轮改动（App 2.16.0）

| # | 接口 | 前 | 后（稳态） | 做法 |
|---|---|---|---|---|
| 1 | /api/agent/sa_skills | 30.4ms | **1.8ms** | SWR 60s + 启动预热 |
| 2 | /api/agent/learning | 14.8ms | **1.6ms** | SWR 60s + 启动预热 |
| 3 | /api/agent/improvement_actions | 23.6ms | **1.8ms** | ensure_actions（每请求写文件）移入 30s 缓存 |

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 37.5ms） |
| audit_snapshot_numbers | 23/23 |
| 系统检查 | ok=true，26 项，fails=[] |
| 验收证据 | Round 36 的 PASS 49 / SKIP 1 / FAIL 0（50 步） |
| 版本 | **2.16.0**（health 实机一致） |
| 文件完整性 | INTEGRITY OK |

## 4. 后续

1. `/api/autonomy/goals` 1.4MB 是最大单响应（传输主导）；如需再降，可做分页/字段裁剪，
   但会改动 UI 契约，需人工确认。
2. soak 脚本可改为 keep-alive 客户端，使 p95 更贴近真实浏览器；当前保留两种口径。
