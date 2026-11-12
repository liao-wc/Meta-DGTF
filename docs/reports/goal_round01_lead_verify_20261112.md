# 目标轮 1 · Lead 独立验证与协调记录

日期：2026-11-12 23:39（Asia/Shanghai）
执行会话：App「DSH 本对话」入口会话（Lead），目标轮 1/256

## 本轮验证（只读采样，未改动源码）

| 项目 | 读数 |
|---|---|
| App | ok=true，版本 2.11.31，engine Meta-DGTF-V2.4.1 |
| DSH | 端口 54353 监听，RPC ok（约 1.8s），app health 中 dsh.ok=true（重启后短暂 false） |
| 统一总控 components | app=dgtf=local_model=true，dsh 采样时刻曾 false（重启竞态） |
| 四闭环 four_loop | four_party=true，dsh_executed=true |
| 端口 | 8765（App）、8772、8773、8788、54353 均监听 |

## 并发写入观测（重要）

本轮期间同一工作区存在另一个正在执行的 Super Agent 工作会话（App 主会话派发），表现为：

- `dgtf_app/server.py` 未提交改动持续增长：+211 / −27 行；文件大小 875196 → 879407 字节，多次写入（23:13、23:15、23:18、23:26）。
- App 8765 进程 PID 多次变化（24860 → 12772 → 13820 → 22548 → 7112 → 23148 → 4300 → 24484 …），即 App 被反复重启。
- 多个验收脚本并发运行：run_super_agent_acceptance.py ×2、super_agent_acceptance_matrix.py、super_agent_unified_check.py、super_agent_batch_check.py、local_sa_e2e_check.py。

## 失败特征（23:35–23:37 采样）

- 全量验收：local_sa_e2e、batch_stress、unified_control FAIL；v2_chain、unified_route、restart_recovery、goal_control_sync、goal_rearm、self_heal PASS。
- 隔离矩阵：local_simple、local_complex、heal FAIL；health、dsh_health、components、four_loop、goal_binding、app_action_map PASS。
- 失败集中在：App 重启窗口内（DSH RPC 超时、会话绑定失效）与多个套件并发改写 `dgtf_memory/agent_console/super_agent_unified_control.json` 时。

## 结论

当前不能判定统一总控通过验收：不是单个稳定缺陷，而是「多写者 + 并发验收 + 重启竞态」导致的观测不稳定；需要先把验收与写入串行化，再做终验。

## 剩余项

1. 评审并提交 `dgtf_app/server.py` 现有未提交改动（+211/−27），避免工作丢失。
2. 验收互斥：为所有验收/检查脚本增加全局锁（同一时刻仅允许一个套件运行），避免并发改写统一总控状态。
3. 重启静默门：App 重启后等待 DSH RPC ok 且端口/健康连续稳定（建议 15–30s）再开始验收。
4. 矩阵 recovery 用例 `needs_recovery_before=null`、recover 后仍 interrupted（recoveries=0），需修正断言或恢复逻辑。
5. 回归复测：统一总控 local 分支曾被自动路由到 v2（start_kind=v2、最终输出为内部 JSON）的问题。
6. App health 的 local_autonomy 警告需确认是否为预期关闭。

## 本轮改动

未修改任何项目文件（仅新增本记录）。
