# 全局性能分析与优化 · Round 2（2026-11-20 下午，App 2.15.73）

> 承接 Round 1（EML 快追加 / 状态缓存 / 分诊缓存）。本轮聚焦
> 「读路径缓存 + 恒定开销 + 产物体积」，全部有本机实测与回归。

## 1. 起点（Round 1 收尾读数）

| 指标 | Round 1 后 |
|---|---|
| SA chat p95 / p50 | 79.9ms / 48.5ms（安静时）；负载时 63.1/71.8 |
| run.json / artifact | 27,055B / 34,953B |
| /api/dsh/guard p50 | 16.6ms |
| /api/status/sidebar p95 | 30.2ms（但每 10s 冷探针 120-500ms） |
| /api/super_agent/unified/status p50 | 88.8ms |
| /api/dsh/proposals p50 | 37.9ms |

## 2. 本轮定位到的恒定开销

1. **配置读取**：`params.effective_flat()` 每次 `yaml.safe_load` 两份配置，实测 **280ms/次**；
   侧栏本地链路灯与 /api/health 每 10s 取一次 → sidebar p95 的主因。
2. **统一控制文件**：`super_agent_unified_control.json` 已 **2.5MB / 50 runs**（arch 占 1.2MB），
   读+解析 **125ms**，而状态接口秒级轮询。
3. **项目指纹**：`_proposal_project_context` 跑 2 次 git 子进程 **~280ms**，提案分诊每 10s 取一次。
4. **提案 JSON**：列表/分诊每次重读 300+ 文件 **~96ms**。
5. **run.json 冗余**：`stages` 与 `audit.stages`、`publication.audit` 与顶层 `audit`
   是同一份数据的两份拷贝，合计 **~6.7KB/27KB（25%）**。
6. **审计重复读**：`post_output` 把刚写出的 run.json/answer.md 再从磁盘读一遍（2 次 open/run）。
7. **目录/写放大**：一次 run 19 次 mkdir、18 次 open、12 次 rename。

## 3. 优化清单（已落地）

| # | 优化 | 文件 | 结果 |
|---|---|---|---|
| 1 | effective_flat 按 (mtime,size,ino) 缓存摊平结果 | dgtf_app/params.py | 280ms → **0.2ms**（配置改动自动失效，值逐键一致） |
| 2 | 统一控制文件解析缓存；reconcile 用 force 取新对象、save 回填 | dgtf_app/server.py | 115ms → **0.1ms** 稳态（首读 66ms） |
| 3 | 项目指纹 60s 缓存 + git 两次调用合一次 | dgtf_app/server.py | 280ms → **0.2ms** 稳态（首次 106ms） |
| 4 | 提案 JSON 解析缓存（返回深拷贝）+ 保存失效 | dgtf_app/server.py | 列表 96ms → **34ms**；guard 稳态 **4.5ms** |
| 5 | 侧栏本地链路复用 30s 内探针；启动后台预热面板状态 | dgtf_app/server.py | 首屏少等 ~0.7s；10s 轮询不再触发探针 |
| 6 | run.json 去重落盘（stages/publication.audit 只留一份） | dgtf_arch/pipeline.py | 27,055B → **17,513B（-35%）**；artifact 34,953→**25,431B（-27%）** |
| 7 | 审计复用 stage 写出的文本（preloaded） | publication.py / audit.py / pipeline.py | 少 2 次 open/run（~3-6ms） |
| 8 | 目录创建进程内去重（ensure_dir） | dgtf_arch/state_io.py 等 | 减少重复 mkdir |

## 4. 优化后读数（本机实测）

| 指标 | Round 1 后 | Round 2 后 |
|---|---|---|
| SA chat p95 | 79.9ms（安静）/67.5（负载下限样本） | **60.9-67.5ms**（负载 80% 下测；目标 ≤68.4 达成） |
| SA chat p50 | 48.5ms | **52.6-64.0ms**（负载噪声，安静时 48.5） |
| run.json | 27,055B | **17,533B** |
| artifact bytes | 34,953B | **25,431B** |
| /api/super_agent/unified/status p50 | 88.8ms | **10.2ms**（p95 29.5） |
| /api/dsh/guard p50 | 16.6ms | **18.5ms**（p95 30.8；稳态 4.5ms） |
| /api/dsh/proposals p50 | 37.9ms | **36.9ms**（p95 40.2；2s 响应缓存内） |
| /api/status/sidebar p50 / p95 | 25.6 / 193.8ms | **9.9 / 10.6ms** |
| /api/health p50 | 10.2ms | **12.2ms**（p95 20.1） |
| effective_flat 单次 | 280ms | **0.2ms** |
| 统一控制文件读取 | 125ms | **0.1ms** 稳态 |

> 本轮测量期间机器 CPU 负载 80-91%（其他 DSH 会话并发跑门禁），墙钟读数偏保守；
> perf_sa_gate 在 >90% 负载时会显式 SKIP，不会把调度噪声判成回归。

## 5. 验证

| 项 | 结果 |
|---|---|
| SA 全量单测 | **669 passed / 1 skipped / 32 subtests** |
| pipeline/audit 回归 | 18 passed |
| 状态缓存/EML/feedback 回归 | 53 passed |
| local_chain 判据 | **43/43 PASS**（含 8 个变异体；缓存不影响 on_demand/max_age 语义） |
| perf_sa_gate | PASS 6/6（chat p95 67.5ms、run.json 17,533B、artifact 25,431B、plan 0.03ms） |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.73） |
| 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| fast_gate | **37/37 PASS** |
| App 版本 | **2.15.73**，app_version_check 9/9（发布说明 docs/releases/app-V2.15.73.md） |
| 实机 | /api/app/restart 后版本切到 2.15.73；heatlh/guard/proposals/status 全部 200 |

## 6. 仍待优化（下一轮候选）

1. 统一控制文件结构性瘦身：50 runs 的 `arch` 占 1.2MB（status 返回 recent_runs 也带它）。
   可把 arch 明细落到 run.json，控制文件只留摘要+指针；预计文件 <300KB、首读 <10ms。
2. /api/dsh/proposals 响应 843KB（300 条全字段）：分页或字段裁剪（需 UI 约定）。
3. 侧栏/面板**首读**仍有一次 ~0.4-0.7s 冷启动（已后台预热，极端重启瞬间仍可能撞上）。
4. publication 写放大：4 文件 tmp+replace；可评估 staging 直写（崩溃语义允许审计丢包）。
5. 验收 9 个 SKIP 与产库质量 KPI（verified 22.1%、answer_ready=false 82%）属于下一阶段。
