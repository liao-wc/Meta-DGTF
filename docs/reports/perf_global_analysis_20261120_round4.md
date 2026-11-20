# 全局性能分析与优化 · Round 4（2026-11-20 下午，App 2.15.75）

> 承接 Round 1-3。本轮处理「提案列表响应体」并修复验收工具回写并发编辑的问题
> （本轮调试中真实发生：未提交的 server.py 修改被 guard_fix_selftest 整文件回写清掉）。

## 1. 起点

| 指标 | Round 3 后 |
|---|---|
| SA chat p95 / p50 | 55.0ms / 43.5ms |
| run.json / artifact | 17,533B / 25,431B |
| 控制文件 | 0.71MB |
| /api/dsh/proposals | 300 条全字段 ~1.1MB（本地实测 843KB-1.12MB） |

## 2. 本轮定位

1. **提案列表响应体**：300 条全字段 1,123.6KB。构成：self_reviews 245KB、task 111KB、
   triage_history 87KB、triage 73KB（其中 project 27KB）、events 71KB、plan 60KB、
   reassessments 27KB。UI 列表只用当前状态/计划/分诊摘要/最近一次复核。
2. **验收工具会回写整文件**：`_mk_guard_fix_selftest.py` 备份/回写整个 server.py，
   验收运行期间其它 Agent 的未提交修改会被一并回滚（本轮实际丢失过一次修改）；
   `_mk_fresh_selftest.py` 同理整文件回写 file_integrity 记录。

## 3. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 提案列表默认投影（保留列表 UI 所需字段；完整记录走 /<id> 或 ?full=1） | dgtf_app/server.py | **1,123.6KB → 538.1KB（-52%）** |
| 2 | guard_fix_selftest 只回滚测试锚点，不再整文件覆盖 server.py | _mk_guard_fix_selftest.py | 并发编辑保留（实测 PASS） |
| 3 | fresh_selftest 仅在记录仍是本测试写入时恢复 | _mk_fresh_selftest.py | 并发刷新不被覆盖 |
| 4 | 版本同步 2.15.74 → 2.15.75（App 代码改动经 release-gate 强制要求） | README/CHANGELOG/docs | app_version_check 通过 |

## 4. 优化后读数

| 指标 | 前 | 后 |
|---|---|---|
| /api/dsh/proposals 响应体 | 1,123.6KB | **538.1KB** |
| /api/dsh/proposals 延迟（稳态） | 37-52ms（随数据量增长） | **17-19ms**（首读 52ms） |
| /api/dsh/proposals?full=1 | — | 1,123.6KB / 79ms（兼容保留） |
| 全量验收 | 11:10 的 40/9/0 | **13:56 复跑 40/9/0**（49 步） |

## 5. 验证

| 项 | 结果 |
|---|---|
| 全量验收（--skip-service） | **PASS 40 / SKIP 9 / FAIL 0** |
| guard_fix_selftest | PASS（损坏判红/恢复判绿），且并发锚点与投影修改均保留 |
| 提案投影字段 | id/status/task/plan/triage 均保留；triage 摘要含 category/priority/action/reason/auto_decision/plan_gap |
| 版本 | 2.15.75，app_version_check 通过；实机重启 5.1s 切版 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.75） |
| 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| fast_gate | **37/37 PASS** |

## 6. 仍待优化（下一轮候选）

1. 提案列表 538KB 仍偏大（task.detail 71KB + plan 60KB）；可评估「列表摘要 + 展开时按 id 取全量」。
2. `/api/health` 探针频率与 p95（~30ms）；可评估后台异步刷新。
3. SA 单测 669 / 验收 40/9/0 需在每次性能改动后保持复跑节奏（本轮验收已复跑）。
4. 质量 KPI：verified 22.1%、answer_ready=false 82%。
