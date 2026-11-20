# 全局性能分析与优化 · Round 3（2026-11-20 下午，App 2.15.74）

> 承接 Round 1/2（EML 快追加 / 读缓存 / 体积去重）。本轮处理
> 「统一控制文件体积」与「staging 写放大」，并把 chat p95 从 64-67ms 压到 55ms。

## 1. 起点（Round 2 收尾）

| 指标 | Round 2 后 |
|---|---|
| SA chat p95 / p50 | 64.4-67.5ms / 52.6-64.0ms（负载 80%） |
| run.json / artifact | 17,533B / 25,431B |
| 统一控制文件 | 2.43MB（50 runs，arch 合计 1.22MB） |
| 控制文件读+解析 | 125ms（缓存前） |
| /api/super_agent/unified/status p50 | 10.2ms |

## 2. 本轮定位

1. **控制文件一半是 arch**：50 runs 的 `arch` 合计 1.2MB（每条约 24KB），而列表/详情
   只用到 layers 计数、audit.status、publication.published/files、external.status、
   native/orchestration 少量字段；完整 arch 另有 run.json 与 async store 两份权威副本。
2. **控制文件每次 run 完成都要全量重写**：2.43MB 写盘 ~150-250ms。
3. **staging 每个文件 tmp+replace**：4 个文件 = 4 次多余 open + 4 次 rename
   （实测 ~2ms/文件）；staging 目录每 run 新建、写完立即审计，原子替换收益有限。

## 3. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 历史 run 的 arch 改存摘要 `dgtf.arch.digest.v1`；latest 保留完整 arch | dgtf_app/server.py | 控制文件 2.43MB → **0.71MB（-71%）** |
| 2 | 控制文件读+解析缓存（Round 2 已有）叠加体积下降 | dgtf_app/server.py | 冷读 125ms → **15ms**；保存 ~65ms |
| 3 | staging 落盘直写（省 tmp+replace），final/audit 仍原子 | dgtf_arch/publication.py | 每 run 省 4 open + 4 replace（~8ms） |

摘要字段覆盖 UI 实际读取面：layers(status)、audit.status、publication(published/files/final_dir)、
external.status、acceptance.status、native、orchestration、artifacts；历史明细仍可从
`/api/sa/feedback/run`（async store / run.json）读取，行为不变。

## 4. 优化后读数

| 指标 | Round 2 后 | Round 3 后 |
|---|---|---|
| SA chat p95 | 64.4-67.5ms | **55.0ms**（perf gate 实测） |
| SA chat p50 | 52.6-64.0ms | **43.5ms** |
| run.json / artifact | 17,533B / 25,431B | 17,533B / 25,431B（不变） |
| 控制文件 | 2.43MB | **0.71MB** |
| 控制文件读+解析 | 125ms | **15.2ms**（缓存后 0.1ms） |
| 控制文件保存 | ~150-250ms | **~65ms** |
| `/api/super_agent/unified/status` p50/p95 | 10.2 / 29.5ms | **8.7 / 9.8ms** |
| 首屏 /api/status/sidebar 首读 | 3653ms（重启竞态样本） | **15.6ms**（预热后） |
| 冷导入 dgtf_arch | 188ms | **128ms** |

## 5. 验证

| 项 | 结果 |
|---|---|
| pipeline/output 审计 | 18 passed |
| 控制文件摘要回归 | 历史 run 返回 digest；latest 保留 11 layers 全量 arch；save 往返后 latest 仍全量 |
| perf_sa_gate | PASS 6/6（chat p95 55.0ms / run.json 17,533B / artifact 25,431B / plan 0.03ms） |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.74） |
| 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| fast_gate | **37/37 PASS** |
| App 版本 | **2.15.74**，app_version_check 通过，实机重启 5.6s 切版 |

## 6. 仍待优化（下一轮候选）

1. 控制文件里 `dispatch_events`（157KB）+ `timeline`（87KB）+ `plan`（27KB）仍是历史大头；
   可对「最近 N 条以外」的 run 同样摘要化（需确认历史面板只读摘要）。
2. `/api/dsh/proposals` 843KB/300 条响应：分页或字段裁剪（需 UI 约定）。
3. `/api/health` p50 ~22ms，仍每 8s 触发本地探针（1.2s 超时保护）；可评估健康缓存 TTL 与探针异步化。
4. SA 单测全量复跑（本轮只跑受影响模块）与一键验收需在稳定负载下补跑。
5. 质量 KPI（verified 22.1% / answer_ready=false 82%）属于下一阶段。
