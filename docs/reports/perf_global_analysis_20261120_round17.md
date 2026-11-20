# 全局性能分析与优化 · Round 17（2026-11-20 下午，App 2.15.89）

> 承接 Round 16。本轮对第三轮接口扫描发现的展示型慢接口加缓存：git status、
> config、分层卡、备份列表。

## 1. 本轮扫描发现（优化前）

| 接口 | p50 |
|---|---|
| /api/git/status | **499.7ms**（大仓 git status + 4 个子进程） |
| /api/config | **361.2ms**（cold，payload 含 oi.stats() 扫几千份产物） |
| /api/readout/hierarchy/latest | **250.6ms**（扫 200 个 packed 找 hierarchy） |
| /api/backup/list | 94.1ms（每个备份算 sha256） |
| /api/agent/fullchain/history | 56.6ms |

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | `_git_status` 加 3s 缓存 | server.py | **588→6.6ms**（二次起） |
| 2 | config 展示缓存 5s → 30s | server.py | 二次 **8.4ms** |
| 3 | hierarchy 内部缓存 15s → 120s（`?fresh=1` 仍强刷） | server.py | 二次 **6.5ms** |
| 4 | backup/list 加 10s 缓存（抽出模块级 `_backup_list_payload`） | server.py | 二次 **7.0ms** |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 首查（冷） | 二次（缓存） |
|---|---|---|---|
| /api/git/status | 499.7ms | 588.4ms | **6.6ms** |
| /api/config | 361.2ms | 22.9ms | **8.4ms** |
| /api/readout/hierarchy/latest | 250.6ms | 548.5ms | **6.5ms** |
| /api/backup/list | 94.1ms | 56.0ms | **7.0ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 数据语义 | 均为只读展示缓存；`?fresh=1`（hierarchy）仍强制刷新 |
| 版本 | 2.15.89，app_version_check 通过，实机 health 返回 2.15.89 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.89） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 42.5ms、run.json 17,533B、artifact 25,431B、app dry 34.0ms） |

## 5. 仍待优化（下一轮候选）

1. library/web 仍 1.37MB（hits + clusters 各一份命中记录）：clusters 精简字段。
2. 上面 4 个接口「首查冷」仍 0.5-0.6s：可加入启动预热（低频接口，优先级低）。
3. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP（需人工/双盲确认口径）。
