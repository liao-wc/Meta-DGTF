# 全局性能分析与优化 · Round 12（2026-11-20 下午，App 2.15.84）

> 承接 Round 11。DSH 事件轮询在 DSH 高负载下仍会干等 15-24s；本轮改为
> 「最后一次成功快照 + 后台刷新（stale-while-revalidate）」。

## 1. 本轮定位

- `/api/dsh/current/events` 的 `session/list` + `session/page` 在 DSH 高负载时
  单次 2-20s；urllib timeout 只是单次 socket 读超时，不等于总时长（分段读会
  持续累加），因此即使设 8s 预算，一次调用仍可能 17-24s。
- 前端轮询 1.5-2s，每个请求都同步等 RPC ⇒ 对话视图卡顿。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | events 改 stale-while-revalidate：有历史快照立即返回（stale=True, stale_ms），后台最多一个刷新线程更新快照 | server.py | 轮询 **17,644ms → 8-34ms** |
| 2 | 首次无快照时仍同步构建；构建成功写入最后快照 | server.py | 只有冷启动第一次可能慢 |
| 3 | session/page 加 8s、session/list 加 6s 预算；events 复用 5s 共享 session/list 缓存 | server.py | 减少慢调用时长与重复 RPC |
| 4 | 启动预热追加一次 `_dsh_current_events(0, 120)`，尽量在用户打开前就有快照 | server.py | 首次打开多为即时/短等待 |

## 3. 优化后读数（实机 HTTP，DSH 处于 2400+ 会话高负载）

| 接口 | 前 | 后 |
|---|---|---|
| /api/dsh/current/events 首次（无快照） | 15-24s | 17.6s（仅冷启动一次） |
| /api/dsh/current/events 轮询（有快照） | 14,802-21,435ms | **8-34ms（stale）** |
| /api/dsh/current/status | 6,267ms 首次 / 5.9ms 稳态 | 不变（6.3s / 5.9ms） |
| /api/dsh/running_sessions | 6,400ms | 17-30ms（Round 11） |

## 4. 验证

| 项 | 结果 |
|---|---|
| 降级字段 | 响应保留原字段，新增 `stale=True/stale_ms`（仅降级时出现） |
| 并发控制 | 后台刷新线程单例，不会因轮询堆积线程 |
| 版本 | 2.15.84，app_version_check 通过，实机 health 返回 2.15.84 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.84） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 43.2ms、run.json 17,533B、artifact 25,431B、app dry 32.7ms） |

## 5. 仍待优化（下一轮候选）

1. events 冷启动首请仍可能等 DSH（17s）：可在无快照时返回 `warming` 占位 + 后台建。
2. /api/library/web 响应 2MB（items/hits/groups/clusters 重复）：裁剪或 gzip。
3. 启动后 ~2.5s 内首次打开读数台可能撞预热并发：加预热完成事件。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
