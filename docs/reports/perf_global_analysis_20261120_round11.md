# 全局性能分析与优化 · Round 11（2026-11-20 下午，App 2.15.83）

> 承接 Round 10。本轮处理「读数台重扫 2.4s」与「DSH 状态接口同步 RPC 阻塞」，
> 并确认 DSH 侧延迟来自外部负载（当前 DSH 有 2400+ 会话，session/list 单次 1-10s）。

## 1. 本轮定位

1. 读数台重扫要解析 217 个 packed.json（1.6s）+ 472 个 run.json（0.3s）+ 494 次
   读头部，产物一变就整轮 2.4s。
2. `/api/dsh/current/status`、`/api/dsh/running_sessions` 每次同步调 DSH
   `session/list`（单次 1-10s，受 DSH 外部负载影响）；多个面板端点各自调用。
3. `/api/dsh/current/events` 的 `session/page` 在 DSH 高负载下单次 2-20s。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | dashboard packed/run JSON 与头部文本按 (mtime_ns,size) 缓存，产物变化只解析新文件 | dashboard.py | 重扫 **2,400ms → 298ms**（冷扫 2.19s 由启动预热承担） |
| 2 | DSH `session/list` 在 RPC 入口统一 3s 缓存，所有调用点共享 | server.py | 多个端点叠加的重复 RPC 消除 |
| 3 | `/api/dsh/running_sessions` 改用后台刷新的 running 集合（非阻塞） | server.py | **6,400/12,560ms → 17/30ms** |
| 4 | `/api/dsh/current/status` 3s 缓存；events 缓存 1s→3s（full 3s→6s） | server.py | status 第二次 **27.6ms**；events 轮询少打 RPC |
| 5 | DSH 失败黑名单 180s→600s + 启动双探测（DSH 不可用时启动阶段即进黑名单） | server.py | 用户前 10 分钟不再吃 8-11s 发现超时 |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 首查 | 稳态 |
|---|---|---|---|
| /api/dsh/running_sessions | 6,400ms | 17.1ms | **30.5ms** |
| /api/dsh/current/status | 6,925ms | 6,239ms（DSH 负载） | **27.6ms**（缓存） |
| /api/dsh/app_state | 6,391ms（Round 8 前） | 7.1ms | **8.4ms** |
| /api/dashboard（预热完成后） | 637ms | — | **14.4ms**；产物变化后重扫 298ms（原 2,400ms） |
| /api/library/local | 6,301ms（Round 8 前） | 319.9ms | **8.5ms** |

函数级：dashboard 冷扫 2,192ms、同签名缓存 100ms、变更重扫 272-298ms。

## 4. 验证

| 项 | 结果 |
|---|---|
| app_full_check | ok=true，55 项，fails=[]（App 2.15.83） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 44.1ms、run.json 17,533B、artifact 25,431B、app dry 34.3ms） |
| 版本 | 2.15.83，app_version_check 通过，实机 health 返回 2.15.83 |

## 5. 仍待优化（下一轮候选）

1. /api/dsh/current/events 仍受 DSH session/page 外部延迟（2-20s）拖累：可加
   「最后一次成功快照 + 超时降级返回 stale」，让 UI 轮询不被卡住。
2. /api/library/web 响应 2MB（items/hits/groups/clusters 重复）：裁剪或 gzip。
3. 启动后 ~2.5s 内首次打开读数台仍可能撞预热并发（实测一次 3.2s）：加预热完成事件。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
