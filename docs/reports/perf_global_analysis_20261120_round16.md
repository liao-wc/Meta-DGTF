# 全局性能分析与优化 · Round 16（2026-11-20 下午，App 2.15.88）

> 承接 Round 15。本轮消除 DSH 事件冷启动的 17-27s 阻塞：无快照时返回
> `warming` 占位并在后台建快照，前端保持当前视图继续轮询。

## 1. 本轮定位

- `/api/dsh/current/events` 冷启动无快照时同步构建（DSH session/list +
  session/page，高负载下 17-27s），对话页白屏卡死；Round 12 的 stale 降级
  只在「已成功过一次」后生效，首开没有兜底。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 无快照时返回 `warming: true`（events 空、running=false），后台线程建首快照 | server.py | 首次请求 **17-27s → 18-25ms** |
| 2 | 前端收到 warming 保持当前视图、下一轮轮询再取 | static/app.js | 对话页不白屏、不覆盖已有内容 |
| 3 | 首快照建好后写入 `_DSH_EVENTS_LAST` 与 3s/6s 缓存，后续走正常/降级路径 | server.py | 第 4 次轮询即返回 60 条真实事件（20ms） |

## 3. 优化后读数（实机 HTTP）

| 请求 | 前 | 后 |
|---|---|---|
| events?full=1 首次 | 17,644-27,141ms | **18.4ms（warming）** |
| events?full=1 第 4 次（快照就绪） | — | **20.2ms（60 条）** |
| events 旧接口（非 full） | 14,802-21,435ms | **64.9-333ms（stale）** |
| /api/dashboard（预热后） | 22.6ms（Round 15） | **46.8ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 字段兼容 | full/non-full 都补 `warming` 标记，其余字段不变 |
| 后台线程 | `_DSH_EVENTS_REFRESH` 单例，轮询不会堆积线程 |
| 版本 | 2.15.88，app_version_check 通过，实机 health 返回 2.15.88 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.88） |
| 系统检查 | ok=true，26 项，fails=[]；首次出现 `app_version_drift`（重启窗口内证据版本瞬时不一致），复跑已清除；常驻 warning 为并发重启/外部自动化未决/证据保鲜 |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 49.5ms、run.json 17,533B、artifact 25,431B、app dry 33.5ms） |

## 5. 仍待优化（下一轮候选）

1. /api/library/web 仍 1.37MB（hits + clusters 各一份命中记录）：clusters 精简字段。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP（均需人工/双盲确认口径）。
3. DSH 侧 2400+ 会话的外部负载：可持续观察或清理策略需用户确认。
