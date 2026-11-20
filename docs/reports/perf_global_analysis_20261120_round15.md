# 全局性能分析与优化 · Round 15（2026-11-20 下午，App 2.15.87）

> 承接 Round 14。本轮把读数台整页快照真正挪进启动预热，首次打开从
> 2.4-3.7s 降到毫秒级。

## 1. 本轮定位

- 读数台整页聚合依赖 `do_GET` 方法内的局部辅助函数（_router_status /
  _real_evidence / _fidelity_status），Round 13 尝试提到模块级时因缩进/作用域
  失败并回滚，导致整页 builder 无法在启动预热中复用缓存，首次打开仍现场聚合。
- 读数台缓存 TTL 15s 短于「启动预热→用户打开」间隔，预热价值被稀释。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 三个辅助函数移到模块级（dedent 校验通过），新增模块级 `_dashboard_payload_build()` + 进程内锁 | server.py | builder 可被预热/请求共用 |
| 2 | 预热时**最先**构建读数台快照（避免被 DSH 探测/一致性等步骤拖到 20s） | server.py | 首次打开 **2.4-3.7s → 22.6ms** |
| 3 | 读数台缓存 TTL 15s → 45s | server.py | 覆盖「预热→打开」窗口；展示型快照滞后可接受 |
| 4 | 并发 builder 加锁 | server.py | 预热与首次请求不重复聚合 |

## 3. 优化后读数（实机 HTTP）

| 指标 | 前 | 后 |
|---|---|---|
| /api/dashboard 首次（重启后 12s） | 2,510.8ms / 3,123.8ms | **22.6ms** |
| /api/dashboard 稳态 | 12.3-24.6ms | **12.6-35.6ms** |
| 函数级 `_dashboard_payload_build` | 冷 3,079ms / 暖 123ms | 冷 3,079ms（移到预热）/ 暖 123ms |

## 4. 验证

| 项 | 结果 |
|---|---|
| 模块级函数 | `_router_status`/`_real_evidence`/`_fidelity_status` 在模块命名空间可解析 |
| 版本 | 2.15.87，app_version_check 通过，实机 health 返回 2.15.87 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.87） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 48.1ms、run.json 17,533B、artifact 25,431B、app dry 14.2ms） |

## 5. 仍待优化（下一轮候选）

1. /api/library/web 仍有 1.37MB（hits + clusters 各一份命中记录）：clusters 精简字段。
2. events 无快照时返回 warming 占位 + 后台建。
3. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
