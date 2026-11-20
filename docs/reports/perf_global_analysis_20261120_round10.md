# 全局性能分析与优化 · Round 10（2026-11-20 下午，App 2.15.82）

> 承接 Round 9。本轮完成第二轮接口扫描，处理「批量导出 6.9s/6.7MB」与
> 面板聚合接口（closed_loop/queue、sa_eml、missions 等）。

## 1. 本轮扫描发现（优化前）

| 接口 | p50 |
|---|---|
| /api/export/outputs | **6,870ms / 6.7MB zip** |
| /api/agent/closed_loop/queue | 320ms / 418KB |
| /api/agent/dgtf/status | 190ms |
| /api/agent/goal | 100ms |
| /api/agent/sa_eml | 99ms |
| /api/agent/missions | 68ms / 75KB |
| /api/agent/improvement_actions / backends / workers | 41-65ms |

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 导出产物：每条记录 glob 一次 outputs/（4167×300）改为一次 os.scandir + bisect 前缀区间找旁挂 | server.py | **6,870ms → 1,245ms** 首导（含 6.7MB 传输） |
| 2 | 同筛选 60s 内复用已打好的 zip（单份缓存，6.7MB 上限） | server.py | 重复导出 **1,245 → 45-58ms** |
| 3 | closed_loop/queue 3s、sa_eml 10s、missions/critiques/workers/improvement_actions 5s 缓存 | server.py | queue 320→**13ms**；sa_eml 99→**7ms**；missions 68→**26ms**；critiques 34→**9ms**；workers 41→**8ms** |

## 3. 优化后读数（实机 HTTP）

| 接口 | 前 | 首查 | 稳态 |
|---|---|---|---|
| /api/export/outputs | 6,870ms | 1,245ms | **45-58ms**（zip 缓存） |
| /api/agent/closed_loop/queue | 320ms | 16.4ms | **13.1ms** |
| /api/agent/sa_eml | 99ms | 77.2ms | **7.2ms** |
| /api/agent/missions | 68ms | 73.2ms | **25.8ms** |
| /api/agent/critiques | 34ms | 29.4ms | **8.9ms** |
| /api/agent/workers | 41ms | 13.1ms | **7.8ms** |
| /api/agent/improvement_actions | 65ms | 51.0ms | **33.8ms** |
| /api/dashboard（预热后） | — | 3,710ms（启动窗口） | **10.0ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 导出语义 | zip 文件名/同名旁挂同上（scandir+bisect 与 glob(stamp+\"*\") 等價） |
| 版本 | 2.15.82，app_version_check 通过，实机 health 返回 2.15.82 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.82） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 41.3ms、run.json 17,533B、artifact 25,431B、app dry 30.4ms） |

## 5. 仍待优化（下一轮候选）

1. /api/export/outputs 首导仍 1.2s（zip 压缩 6.7MB）：可评估 ZIP_STORED 或后台预打包。
2. 启动后 ~2.5s 内首次打开读数台可能撞预热并发（实测一次 3.7s）：加预热完成事件。
3. /api/library/web 响应 2MB（重复结构）：裁剪或 gzip。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
