# 全局性能分析与优化 · Round 9（2026-11-20 下午，App 2.15.80）

> 承接 Round 8。本轮处理「静态资源重复传输」与「读数台冷启动并发窗口」。

## 1. 本轮定位

1. 静态资源（app.js 1,084,177B、style.css 245KB、index.html 102KB）以
   `Cache-Control: no-store` 返回，**每次页面加载都重新传输 ~1.4MB**；
   但资源 URL 已带 `?v=<版本>` 缓存串，缺的是条件请求（ETag/304）。
2. 读数台 `dash.scan()` 冷启动全量扫描 ~2.4s；首次打开会撞上启动预热/冷缓存。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 静态资源加 ETag（按 mtime/size 缓存哈希）+ `Cache-Control: no-cache`；If-None-Match 命中返回 304 且无正文 | server.py | 重载 **151.8ms → 7.8ms（0 正文）**，最多少传 ~1.4MB |
| 2 | App 启动后台预热 `dash.scan()`（2.4s 冷启动移出请求路径） | server.py | 读数台缓存后 **14.5ms**（211.9KB） |

## 3. 优化后读数

| 指标 | 前 | 后 |
|---|---|---|
| 静态资源首次加载（app.js 1MB） | 200 / 1,084,177B / ~150ms | 200 + ETag / ~151.8ms（不变） |
| 静态资源**重载**（条件请求） | 200 / 1,084,177B / ~150ms | **304 / 0B / 7.8ms** |
| /api/dashboard（预热完成后） | 162ms（Round 8 稳态） | **14.5ms**（15s 缓存内） |

## 4. 验证

| 项 | 结果 |
|---|---|
| 304 判定 | 首次 200 带 ETag；If-None-Match 相同 → **304、0 字节**（7.8ms） |
| ETag 失效 | 按 (mtime_ns,size) 缓存，文件一改哈希立即变化（不会返回旧版） |
| 版本 | 2.15.80，app_version_check 通过，实机 health 返回 2.15.80 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.80） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/自动化标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 51.8ms、run.json 17,533B、artifact 25,431B、app dry 29.0ms） |

## 5. 仍待优化（下一轮候选）

1. 启动后 ~2.5s 内首次打开读数台仍可能撞上预热并发（实测 2.8s 一次）；
   可让 dashboard 首次请求等待预热完成（事件）或返回 warming 占位。
2. /api/library/web 响应 2MB（items/hits/groups/clusters 重复）：裁剪或 gzip。
3. /api/dsh/current/status·events 在 DSH 未运行时仍可能 >8s 超时。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP。
