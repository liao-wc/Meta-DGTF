# 全局性能分析与优化（2026-11-20，App 2.15.72 / SA V0.14.0 / 引擎 V2.4.1）

> 目标：对项目做全局分析，找出性能瓶颈并优化到可验证的最优点。
> 方法：门禁基线 → cProfile 定位 → 定点优化 → A/B 与回归测试 → 实机复测。
> 本轮所有数字均为本机同一数据集、同一时段实测，不用估算代替。

## 1. 优化前基线（2026-11-20 12:50）

| 类别 | 指标 | 读数 | 来源 |
|---|---|---|---|
| SA 流水线 | pure-chat p95 / p50 | 127.9ms / 101.2ms | docs/perf_sa_latest.json（13:09 前） |
| SA 流水线 | app dry-run p95 | 35.5ms | 同上 |
| SA 流水线 | 冷导入 dgtf_arch | 148ms | 同上 |
| 产物 | run.json / artifact | 27055B / 34953B | 同上 |
| EML | memory.jsonl | 48.14MB / 27552 事件 | 文件 stat |
| EML | 整湖加载 | 1250ms/次 | 本机基准（3 次） |
| 自反馈 | record_arch 中位数 | 466ms（GC 后旧路径） | A/B 实测 |
| App API | /api/dsh/guard p50 | 452.9ms | 6 次 HTTP 实测 |
| App API | /api/status/sidebar p95 | 657ms（冷/高负载） | 6 次 HTTP 实测 |
| 门禁 | fast_gate | 36/37（snapshot_numbers 红） | fast_gate |
| 验收 | final_acceptance --skip-service | PASS 40 / SKIP 9 / FAIL 0 | docs/acceptance_latest.json |

## 2. 瓶颈定位（证据）

1. **EML 追加重放整湖**：每条 pipeline run 的 `FeedbackMemory._record_eml` 都构造
   `MemoryLake(path)`，把 48MB/27552 行 JSONL 全量回放只为续 seq/clock。
   单次 1250ms，是 SA 真跑里最大的固定开销。
2. **状态文件读放大**：cProfile 显示 10 次 run 中 111 次 `read_text`、282 次 open，
   open 本身在 Windows 上平均 1.7-4.6ms（安全软件扫描）：
   action_stats.json 3 读 3 写/run、episodes.jsonl 2 读/run、q_table/backend_q/semantic 各 1 读/run。
3. **审计重复读**：`audit.post_output` 先读 run.json 解析，再做 secret/大小扫描时又读一次
   run.json（staging 文件 ~9.5ms/次）。
4. **提案分诊无缓存**：`_proposal_triage` 遍历 300+ 提案文件（~500ms），而
   `/api/status/sidebar`（3s TTL）与 `/api/dsh/guard` 每次请求都会触发；
   `_guard_autofix_scan` 再读一次目录（~95ms）。
5. **门禁内容过期**：CHANGELOG 首行被后续 App 条目改写后不再包含引擎版本，
   `snapshot_numbers` 判红（fast_gate 36/37），属于内容同步问题而非代码回归。

## 3. 优化清单（已落地）

| # | 优化 | 文件 | 机制 |
|---|---|---|---|
| 1 | EML 追加快路径 | dgtf_super_agent/src/dgtf_v2_port/memory.py | 新增 `tail_state`（只读尾 256KB 续 seq/clock）+ `append_direct`（memory_lock 串行、同格式落盘、尾状态缓存）；`_record_eml` 改走快路径，旧整湖回放仅作回退 |
| 2 | EML 热文件压缩 | scripts/eml_gc.py | `--keep-last 500 --compact-semantic`：语义按 key 保留最新，旧事件进 archive（不删除），48.1MB→7.9MB |
| 3 | 状态读缓存 | dgtf_super_agent/src/dgtf_arch/state_io.py（新增） | 按 (mtime_ns,size,ino) 失效；读返回副本；写后同步缓存；行数缓存供 prune 阈值 |
| 4 | action stats 批量写 | action_runtime.py | `record_many` 一次 load + 一次写，trace_arch 的 3 条统计合并 |
| 5 | 审计去重读 | audit.py | post_output 的 run.json 只读一次，解析与 secret/大小扫描复用 |
| 6 | 提案分诊缓存 | dgtf_app/server.py | `_proposal_triage` 10s TTL + 保存显式失效；guard 展示 scan 5s 缓存（autofix 仍新鲜计算） |
| 7 | 门禁内容修复 | CHANGELOG.md | 首行补「· 引擎 V2.4.1」，snapshot_numbers 23/23 恢复 |

## 4. 优化后读数（2026-11-20 13:05-13:20）

| 指标 | 优化前 | 优化后 | 变化 |
|---|---|---|---|
| record_arch 中位数（真实 root） | 466ms | **6.0ms** | -98.7% |
| _record_eml 单次 | 313ms（GC 后旧路径）/1250ms（GC 前） | **1.95ms** | -99.4%（对比 GC 前） |
| EML memory.jsonl | 48.14MB / 27552 事件 | **7.86MB / 15872 事件** | -83.7% 体积 |
| MemoryLake 整湖加载 | 1250ms | **313ms** | -75% |
| SA pure-chat p95 | 127.9ms | **79.9ms** | -37.5% |
| SA pure-chat p50 | 101.2ms | **48.5ms** | -52% |
| app dry-run p95 | 35.5ms | **21.0ms** | -41% |
| 冷导入 dgtf_arch | 148ms | **111ms** | -25% |
| /api/dsh/guard p50 | 452.9ms | **16.6ms** | -96.3% |
| /api/status/sidebar p95 | 657ms | **30.2ms** | -95.4% |
| run.json / artifact | 27055B / 34953B | 27055B / 34953B | 不变（未动产物结构） |
| fast_gate | 36/37 | **37/37** | 恢复全绿 |

## 5. 验证

| 项 | 结果 |
|---|---|
| SA 单测 | **669 passed / 1 skipped / 32 subtests**（含新增 4 条 EML/状态缓存回归） |
| 新增回归 | append_direct 续号/整湖可解析/空文件；state cache 外部写失效/写后同步/副本安全/行数缓存 |
| perf_sa_gate | PASS 6/6（chat p95 79.9ms、plan 0.01ms、run.json 27KB、artifact 35KB、cold import 111ms、app dry 21ms） |
| fast_gate | PASS 37/37 |
| app_full_check | ok=true，55 项，fails=[]（warnings：pending=5/knowledge=1、V2 策略按设计冻结） |
| App 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| 实机重启 | /api/app/restart 后 **4.2s** 恢复，/api/health version=**2.15.72** |
| 版本一致性 | app_version_check 9/9 PASS（2.15.72，静态 ?v=2.15.72） |
| 数据完整性 | EML id 连续（evt-035914/035915）、tail_state 一致、整湖回放 15872 事件可读；GC 前备份 memory.jsonl.20261120_125513.bak，归档 memory.archive.jsonl |
| 全量验收 | `final_acceptance.py --skip-service`（本轮复跑，见 docs/acceptance_latest.json） |

## 6. 仍待优化（按收益排序，留给后续轮次）

1. **SA chat p95 79.9ms > M0 基线 45.6ms**：剩余成本在 publication 写 6 文件（~6ms）、
   审计正则扫描 35KB（~5ms）、18 次/run 文件 open、每 10 轮 consolidate 读 episodes（~19ms）。
   目标：p95 ≤ 68ms（基线×1.5 内），手段：publication 批量写/临时目录复用、audit 正则预编译复用、
   consolidate 异步化。
2. **run.json 27KB（基线 24.6KB，+10%）**：定位哪个字段膨胀（events 120 条上限、orchestration_plan），
   在不丢审计信息前提下去冗余。
3. **/api/dsh/proposals**：返回 300 条/843KB，p50 34ms、p95 201ms。可加分页/字段裁剪/ETag。
4. **/api/super_agent/unified/status?run_id=none** p50 88.8ms：疑似扫描 runs 目录，可加最近 run 索引缓存。
5. **验收 SKIP 9**：均为 --skip-service 显式跳过（judge_fastfail/generate_batch/graph_decode/fx_anchor_replay/
   app_selftest/fused_full_chain/auto_mode_local/e2e_app_local/sa_arch_e2e），需要本地服务时补跑。
6. **产库质量**：packed=217 中 verified=48（22.1%）、answer_ready_false=178（82%）、重复题 17 组、
   配对缺口 39/1224——属于质量/数据治理 KPI，需预算与人工确认。
7. **真跑预算截断产生 __BUDGET_STOP__ 占位**：提案 prop-manual-19205b4f57 待人工设计评审。

## 7. 风险与约束

- 状态缓存按 stat 失效；跨进程写入会被识别。极端情况下（同尺寸、同一时间戳覆盖写）理论窗口极小；
  写路径均由本进程 store_json 同步，App 单进程为常态。
- EML 压缩只归档不删除（archive 文件保留全部 11682 条），语义事件按 key 保留最新；
  GC 前有全量备份。
- App 重启会轮换内存状态（token 文件保留），本轮已实机验证 4.2s 恢复。
- 本轮未改引擎核心算法/质量门，只改 I/O 路径与缓存；引擎 V2.4.1 未变。
