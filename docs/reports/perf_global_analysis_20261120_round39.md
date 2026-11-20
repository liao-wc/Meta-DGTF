# /api/autonomy/goals 瘦身 · Round 39（2026-11-20 夜间，App 2.16.1）

> 全局最大单响应（1.4MB）里 ~80% 是 `result`（历史执行结果）字段，而自主循环面板
> 只渲染 id/title/status ⇒ 新增 `?slim=1` 白名单投影，面板改用它。

## 1. 数据事实（修复前）

| 项 | 数值 |
|---|---|
| goals.json 磁盘 | 1,614.8KB |
| 目标条数 | 101（failed 48 / active 36 / done 17） |
| 响应体 | 1,403.1KB |
| 字段占比 | `result` **1,124.1KB chars（~80%）**、evidence 27.5KB、objective 12.6KB |
| UI 实际使用 | 仅 `status`、`title`/`id`（前 8 条） |

## 2. 改动（App 2.16.1）

| # | 改动 | 说明 |
|---|---|---|
| 1 | `autonomy_api.goals(slim=False)` | `slim=1` 时按 13 个轻字段白名单投影；全量默认保留 |
| 2 | `handle()` 解析 `?slim=1/true/yes` | 只影响该只读接口 |
| 3 | `app.js` 自主循环面板改用 `?slim=1` | UI 渲染字段不变 |

## 3. 实测（keep-alive，重启后）

| 接口 | 延迟 | 体积 |
|---|---|---|
| /api/autonomy/goals（全量） | 24.9ms | 1,403.1KB |
| **/api/autonomy/goals?slim=1（面板用）** | **2.9ms** | **46.9KB（-96.7%）** |

远程/局域网经 gzip 后 slim 响应 <10KB；全量接口保持兼容（排障/自动化仍可读）。

## 4. 验证

| 项 | 结果 |
|---|---|
| JS 语法检查 | app.js OK（node --check 经 js_syntax_check） |
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 31.5ms） |
| audit_snapshot_numbers | 23/23 |
| 系统检查 | ok=true，26 项，fails=[] |
| 验收证据 | Round 36 的 PASS 49 / SKIP 1 / FAIL 0（50 步） |
| 版本 | **2.16.1**（health 实机一致） |

## 5. 后续

1. 其他大响应（proposals 538KB / library/web 700KB）字段较扁平，暂不瘦身；
   若继续增长可用同样「投影 + 全量兼容」模式。
2. 质量 KPI 的引擎侧可修项（表达契约 47 条 / 过程合同 30 条）仍是后续质量迭代重点。
