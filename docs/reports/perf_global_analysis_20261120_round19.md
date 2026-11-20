# 全局性能分析与优化 · Round 19（2026-11-20 下午，App 2.15.91）

> 承接 Round 18。本轮把 DSH 会话页 RPC 做成共享缓存，并给「当前会话消息」
> 加 stale-while-revalidate + warming 占位：8-16s 的首查阻塞全部消除。

## 1. 本轮定位

| 接口 | 优化前 |
|---|---|
| /api/dsh/current/messages?limit=80 | **8,646-16,855ms**（DSH session/page 8-15s） |
| /api/dsh/sessions/<id>/messages | >15s（超时） |
| /api/dsh/current/events?full=1 | 已 warming（Round 16） |

多个 DSH 视图端点各自调 session/page，DSH 高负载时彼此放大。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 新增 `_dsh_session_page_cached`（2s 共享缓存、最多 8 键），当前消息/整段事件/任意会话消息/步骤共用 | server.py | 同参数 2s 内只打一次 DSH |
| 2 | `_dsh_current_messages` 的 session/list 走共享 3s 缓存 | server.py | 少一次重 RPC |
| 3 | `/api/dsh/current/messages` 改 SWR：有快照立即返回（stale），无快照返回 warming + 后台建 | server.py | **首查 8-16s → 5-7ms（warming）**；有快照后 7.5-25ms（stale） |
| 4 | `_dsh_session_records` / `_dsh_session_messages` / `_dsh_session_steps` 统一走共享缓存 | server.py | 任意会话视图不再各自打 RPC |
| 5 | 启动预热追加「当前消息」快照（25s 后台预算） | server.py | 冷启后尽快有真实数据 |

## 3. 优化后读数（实机 HTTP）

| 请求 | 前 | 后 |
|---|---|---|
| /api/dsh/current/messages?limit=80 首次 | 8,646-16,855ms | **5.6-24.7ms（warming）** |
| /api/dsh/current/messages?limit=80 有快照 | 15,034ms | **7.5ms（stale）** |
| /api/dsh/current/events?full=1 | 29.6ms（warming） | 29.6ms |

## 4. 验证

| 项 | 结果 |
|---|---|
| 字段兼容 | 正常响应字段不变；降级加 stale/stale_ms；首建加 warming |
| 版本 | 2.15.91，app_version_check 通过，实机 health 返回 2.15.91 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.91） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 43.7ms、run.json 17,533B、artifact 25,431B、app dry 27.3ms） |

## 5. 仍待优化（下一轮候选）

1. /api/library/web hits 800 条长 claim（~680KB）：分页或 claim 截断 + 详情展开。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP（需人工/双盲确认口径）。
