# 慢只读聚合 SWR + 质量索引落盘缓存 · Round 33（2026-11-20 晚间，App 2.15.99）

> 第三轮全局扫描发现 3 个残留慢接口：v2main/health（1.2s）、会话列表（0.57-17.5s）、
> v2main/history（0.69s）；本轮用 SWR + 落盘缓存全部消除首屏等待。

## 1. 新增 `_swr_cached()`（stale-while-revalidate）

| 接口 | 前 | 后（首查/稳态） |
|---|---|---|
| /api/agent/v2main/health | **1,196ms** | **37.6 / 17.2ms** |
| /api/agent/v2main/history | **686ms** | **44.4 / 48.5ms** |
| /api/agent/eml | 69.7ms | **22.5 / 23.0ms** |
| /api/agent/fullchain/history | 69.1ms | **23.2 / 36.7ms** |
| /api/agent/backends | 40.1ms | **31.5 / 22.8ms** |
| /api/chats | **567.8ms**（冷启 17.5s） | **28.8 / 10.6ms**（重启后，见 §2） |

机制：有旧值立即返回、后台单线程刷新；冷启动首值由启动预热构建。

## 2. 会话列表质量索引落盘缓存（决定性优化）

- `/api/chats` 冷启动要对 `outputs/**` 全部 packed（~2,465 个）逐个解析建质量索引，
  实测 **17.5s**；此前每次 App 重启都会重算。
- `dashboard.py` 新增 `dgtf_memory/dashboard_qi_cache.json`：按 packed 指纹
  （数量+最大 mtime）落盘复用。
- 实测：冷算 17.5s → 重启后首次 /api/chats **28.8ms**、二次 10.6ms。

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS**（含 app_perf_budget） |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 28.0ms） |
| 文件完整性 | INTEGRITY OK |
| 系统检查 | ok=true，26 项，fails=[]；warning 为并发重启/无头自动化/证据时间戳（本轮多次重启+UI 自动化所致，非功能失败） |
| 版本 | **2.15.99**，health 实机一致 |

## 4. 后续

1. 启动预热顺序可继续优化（会话列表冷算最慢，已在预热中优先，但高负载下仍可能
   在首 10s 内被请求撞上并在另一线程重复计算；落盘缓存已使重启后不再触发）。
2. 质量 KPI 口径（verified 22.1% / answer_ready=false 82%）仍需人工确认。
