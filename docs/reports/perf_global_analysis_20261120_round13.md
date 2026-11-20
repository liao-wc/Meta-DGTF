# 全局性能分析与优化 · Round 13（2026-11-20 下午，App 2.15.85）

> 承接 Round 12。本轮给 DSH 事件首快照加预热预算、读数台聚合加异常兜底；
> 期间发现并修复了一个「整页 builder 提到模块级导致 NameError/断连」的回归。

## 1. 本轮定位

1. DSH 事件快照在 DSH 高负载时首次构建可达 17-27s；Round 12 的 8s 预算会让
   预热也失败，导致用户第一次轮询仍要现场等。
2. 读数台聚合链上任何异常都会让 HTTP handler 直接断开（RemoteDisconnected），
   前端只看到网络错误、没有可读原因。
3. 尝试把整页 builder 提到模块级以便启动预热同一份缓存——builder 依赖
   do_GET 方法内的局部辅助函数（_router_status/_real_evidence/_fidelity_status），
   提到模块级即 NameError，已回滚到方法作用域。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 事件预热单独给 25s `session/page` 预算（用户请求侧仍 8s） | server.py | 后台可把首快照建出来；其后轮询 stale 8-77ms |
| 2 | 读数台接口 try/except 兜底：聚合异常返回 JSON 500 | server.py | 不再 RemoteDisconnected，前端能显示错误 |
| 3 | 回滚模块级 dashboard builder，保留方法内嵌套（依赖局部辅助函数） | server.py | 修复本轮引入的断连回归 |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 后 |
|---|---|---|
| /api/dashboard（预热完成后） | 14.4ms（Round 11） | **22.5-30.7ms** |
| /api/dashboard 首次（启动窗口） | 2.4-3.7s | 2.6s（预热未完成时） |
| /api/dsh/current/events 轮询（有快照） | 8-34ms（Round 12） | **8-77ms（stale）** |
| /api/dsh/current/events 首次 | 17.6s | 27.1s（DSH 本次更慢；预热 25s 后台仍在跑） |

## 4. 验证

| 项 | 结果 |
|---|---|
| 回归修复 | 读数台恢复 200/211.9KB；不再 RemoteDisconnected |
| 事件降级 | 首次之后轮询 stale=True、40-77ms，后台刷新线程单例 |
| 版本 | 2.15.85，app_version_check 通过，实机 health 返回 2.15.85 |
| app_full_check | 首次因并发重启写文件冲突误报 1 项，复跑 **55 项 ok、fails=[]**（App 2.15.85） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 52.4ms、run.json 17,533B、artifact 25,431B、app dry 24.1ms） |

## 5. 仍待优化（下一轮候选）

1. events 无快照时返回 `warming` 占位 + 后台建（需前端容忍空列表一次）。
2. /api/library/web 响应 2MB（items/hits/groups/clusters 重复）：裁剪或 gzip。
3. 读数台首屏与预热并发：可加预热完成事件，让首次请求等 ≤1s 后命中缓存。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
