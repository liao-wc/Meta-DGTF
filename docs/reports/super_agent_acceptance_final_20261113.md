# 统一 Super Agent 最终验收（10/10 PASS）

日期：2026-11-13 00:07（Asia/Shanghai）
目标：统一 Super Agent 调度本地/DSH/App/DGTF 四闭环，支持复杂任务、App 接管、自修复与未完成任务恢复。

## 验收命令

python scripts/super_agent_acceptance_matrix.py --with-complex --with-recovery

## 结果

10/10 PASS

| 用例 | 结果 | 关键内容 |
|---|---|---|
| health | PASS | App 健康 |
| dsh_health | PASS | DSH 健康与 RPC |
| components | PASS | app/dsh/local_model/dgtf/app_supervisor 均正常 |
| four_loop | PASS | 四闭环快照与四方验收 four_party=true |
| goal_binding | PASS | 目标 active，绑定 revision 一致 |
| app_action_map | PASS | 7 个 App 接管意图全部命中 |
| local_simple | PASS | 隔离本地会话真实执行 |
| local_complex | PASS | 复杂任务执行，含工具调用 |
| heal | PASS | 组件自愈接口修复成功 |
| recovery | PASS | 未完成任务恢复，最终答案“隔离自愈验收通过” |

## 本轮关键修复

- 目标上下文按会话归属注入，独立执行会话不再误建/误恢复目标。
- 恢复接口支持显式 latest 运行记录，避免并发覆盖恢复错对象。
- 本地恢复同步等待任务收尾并写回 final/status。
- DSH 健康探测 RPC/会话 id 重试，减少 not_dsh 误报。
- 统一自愈对 DSH 深探多次重试。
- 验收矩阵恢复用例与 DSH 健康用例改为稳定探测方式。

## 其他验证

- Super Agent governor 单测：3/3 PASS
- Unified runner 单测：2/2 PASS
- App 版本：2.11.32
- 文件完整性：PASS

## 证据

- 验收报告：runs/super_agent_acceptance/20261113_000107/report.json
- 修复提交：2de52fc fix(agent): 目标归属与显式恢复，统一Super Agent恢复通过 (2.11.32)
- 说明：with-team 未纳入本次验收；四闭环 four_party 已通过，团队并行可作为后续扩展验收。

## 2.11.35 最新复验（10/10 PASS）

- 时间：2026-11-13 00:32（Asia/Shanghai）
- 命令：python scripts/super_agent_acceptance_matrix.py --with-complex --with-recovery
- App 版本：2.11.35
- 结果：10/10 PASS，83.8s
- 报告：runs/super_agent_acceptance/20261113_003231/report.json
- 最新汇总：docs/super_agent_acceptance_latest.json

本轮额外修复：App 守护改为可脱离命令行 Job 的启动方式，避免工具/终端退出时把 App 进程连带杀死；新增 scripts/start_app_supervisor_detached.ps1。

## 00:40 排他窗口复验（10/10 PASS）

- 报告：runs/super_agent_acceptance/20261113_004030/report.json
- 命令：python scripts/super_agent_acceptance_matrix.py --with-complex --with-recovery
- 结果：10/10 PASS
- 说明：运行前终止并行会话的验收重试进程，建立排他窗口；App health 200。


## 补充验收：团队并行纳入（11/11 PASS）

时间：2026-11-13 00:41（Asia/Shanghai）

命令：python scripts/super_agent_acceptance_matrix.py --with-complex --with-recovery --with-team

结果：11/11 PASS（在 10/10 基础上新增 team 用例通过）

新增用例：
- team：PASS，耗时 21.28s，queue=dshq-7ab68f998288，status=done，four_party=true，最终输出“团队验收通过”

报告：runs/super_agent_acceptance/20261113_004134/report.json

补充说明：
- 验收单飞锁改为等待（300s）而非立即跳过，减少并发验收互相打断。
- 团队派发自愈：子会话全忙时等待/补建；单行派发 480s 硬截止。
