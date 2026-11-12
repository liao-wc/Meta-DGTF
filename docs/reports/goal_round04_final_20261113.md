# 目标轮 4 · 最终验收与收束

日期：2026-11-13 00:55（Asia/Shanghai）
执行会话：App「DSH 本对话」入口会话（Lead），目标轮 4/256
App 版本：2.11.35

## 验收目标

统一本地 / DSH / App / DGTF 四环路由单一 Super Agent 会话调度执行、显示过程与输出；
接管 App；让 Super Agent 真正跑在 V2 架构并承担复杂任务；任一环节故障可自我修复、
恢复服务并续跑未完成任务；经大量实机测试后通过验收。

## 验收证据

### 1. 单次全量套件（10/10 PASS）

`docs/super_agent_acceptance_latest.json`：ok=true，elapsed 160.0s：
local_sa_e2e / batch_stress / v2_chain / v2_auto_route / unified_route /
unified_control / restart_recovery / goal_control_sync / goal_rearm / self_heal 全 PASS。

### 2. 隔离矩阵（10/10 PASS，多轮）

- 2026-11-13 00:01 本会话：runs/super_agent_acceptance/20261113_000107（10/10）
- 00:32、00:40 复验：runs/super_agent_acceptance/20261113_003231、20261113_004030（均 10/10）
- 00:41 补充团队并行：runs/super_agent_acceptance/20261113_004134（11/11，team PASS）
- 本轮本会话复跑：10/10 PASS（runs/_r4_matrix.log）

覆盖 health / dsh_health / components / four_loop / goal_binding / app_action_map /
local_simple / local_complex / heal / recovery（+ team）。

### 3. 本轮分组式全量复验（10/10 PASS）

| 分组 | 套件 | 结果 |
|---|---|---|
| A | local_sa_e2e / v2_chain / v2_auto_route / unified_route | PASS（runs/accept_r4_A.json） |
| B | batch_stress / goal_control_sync / self_heal | PASS（runs/accept_r4_B.json） |
| C | restart_recovery / goal_rearm | PASS（runs/accept_r4_C.json） |
| D | unified_control | PASS 95.5s（runs/accept_r4_D.json） |

### 4. 门禁与运行态

- fast_gate：**31/31 PASS**；app_version_check ok；App 2.11.35 health ok
- DSH：state=ok，RPC 308ms–2.1s；8772 ready / 8773 up
- four_loop：four_party=true，dsh_executed=true

## 本轮修复

- DSH 健康探针并发去重（`_DSH_PROBE_LOCK` + TTL 45s + busy 复用），消除多探测源互踩导致的 not_dsh。
- `_agent_route` 路由前等待 DSH 缓存预热（最多 3s）+ 端口兜底，修复重启后执行类任务误路由本地。
- App 2.11.34 / 2.11.35 发布说明、CHANGELOG、NAMING、快照/矩阵/总览同步。

## 已知限制（不阻塞验收）

1. `local_autonomy` 警告：`dsh_super_agent_takeover=true` ⇒ dsh_required=true，按设计关闭“完全本地自主”判定。
2. 并行工作会话会强杀外部验收进程（已通过排他窗口规避）；单飞锁改为等待 300s。
3. 全量套件建议以排他窗口运行；并发期应报告 partial。
4. 工作区仍有并行会话的在途未提交改动（server.py / supervisor / 验收脚本 / 文档）。

## 结论

目标所列能力均已实机验证通过：统一调度、App 接管、V2 执行、四闭环、自愈与恢复、
复杂任务、团队并行；矩阵 10/10（含 11/11 团队）与全量套件 10/10 均 PASS。
判定：**目标达成，通过验收**。
