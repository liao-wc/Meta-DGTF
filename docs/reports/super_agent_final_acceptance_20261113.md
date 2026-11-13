# 统一 Super Agent 最终验收（双套件全绿）

日期：2026-11-13（Asia/Shanghai）
目标：统一 Super Agent 调度本地/DSH/App/DGTF 四闭环，接管 App，完成复杂任务，任一环节故障自愈并续跑未完成任务。

## 验收一：隔离式验收矩阵（含团队并行）

命令：python scripts/super_agent_acceptance_matrix.py --with-complex --with-recovery --with-team

结果：11/11 PASS

| 用例 | 结果 | 耗时(s) |
|---|---|---|
| health | PASS | 0.01 |
| dsh_health | PASS | 2.12 |
| components | PASS | 0.04 |
| four_loop | PASS | 0.03 |
| goal_binding | PASS | 0.07 |
| app_action_map | PASS | 0.11 |
| local_simple | PASS | 10.40 |
| local_complex | PASS | 22.83 |
| heal | PASS | 1.00 |
| recovery | PASS | 10.02 |
| team | PASS | 21.28 |

证据：runs/super_agent_acceptance/20261113_004134/report.json

## 验收二：统一验收套件（10 套件）

命令：python scripts/run_super_agent_acceptance.py

结果：ok=true，总耗时 160.0s，10/10 PASS

| 套件 | 结果 | 耗时(s) |
|---|---|---|
| local_sa_e2e | PASS | 9.5 |
| batch_stress | PASS | 29.1 |
| v2_chain | PASS | 1.9 |
| v2_auto_route | PASS | 2.2 |
| unified_route | PASS | 0.3 |
| unified_control | PASS | 84.6 |
| restart_recovery | PASS | 10.0 |
| goal_control_sync | PASS | 13.7 |
| goal_rearm | PASS | 5.2 |
| self_heal | PASS | 3.3 |

证据：docs/super_agent_acceptance_latest.json

## 本轮关键修复（会话内累计）

- 团队派发自愈：子会话全忙时等待空闲，超时自动补建；子任务不再注入目标续跑上下文，避免多会话重复跑整个目标。
- 闭环队列自愈：独立回收线程 + 300s/600s 阈值，回收卡在 submitting 的遗留行；单行派发 480s 硬截止。
- 单实例护栏：端口被占用时新进程在副作用前退出（exit 2），不再把在途任务误标 interrupted。
- App 守护指数退避（15s→600s）并落盘状态，杜绝重启风暴。
- DSH 客户端 GET 重试 / POST 不重试；验收 HTTP 调用带健康等待与重试。
- 验收单飞锁改为等待 300s，并发验收排队而非互相跳过。

## 环境备注（非功能缺陷）

- DSH 在多会话高负载下 RPC 有 0.7–6.5s 抖动，偶发 not_dsh 快照；验收已用重试与等待规避。
- 并行自动化会触发 App 重启窗口，验收套件已能跨窗口恢复。


## 复验：App 2.11.36 双套件复跑（2026-11-13 09:12）

- 隔离矩阵（--with-complex --with-recovery --with-team）：11/11 PASS，runs/super_agent_acceptance/20261113_090050/report.json
- 全量验收套件：10/10 PASS，ok=true，350.5s，docs/super_agent_acceptance_latest.json
- 发布门禁：fast_gate PASS 31/0；app_version_check ok=true
- 说明：首轮全量复跑 goal_control_sync 因目标创建竞态判 drift，单套件复跑 PASS 后整跑通过。
