# 效率优化轮：对话/任务延迟与迭代流程

## 真实瓶颈

- 异步层调用不存在的 chat_orchestrator.can_local_task，异常被吞 →
  _fast_local=False → 本地快路任务仍走 DSH bind，实测多等 ~12s。
- 每次对话重复扫描长期记忆/重复远程路由。
- 短对话也预启动本地 worker，浪费 CPU/本地模型。

## 修复

- 补齐 can_local_task（只判定不执行）：读文件/列目录/python print/allowlist git。
- 长期记忆检索 300s 缓存。
- 路由决策 300s 缓存（相同问题/任务不重复调用 planner）。
- 短对话不预启动本地 worker；remote 失败才启动兜底。

## 实测

- 同一本地任务连续两次：
  第一次 3.1s，第二次 1.1s（修复前第二次 13.0s）。
- 纯对话：约 3.1s（remote worker ~1.3s）。
- 本地 git 命令任务：2.5s。

## 回归

- SA 全套：914 passed / 1 skipped / 0 failed（475s）。
- 对话/编排测试：16 passed。
- fast_gate：42/42 PASS。
- App 2.16.324，health warnings=[]，余额 ¥20.24。

## 工作方式效率

- 本轮合并为一次发布（2.16.323/324），不再每个小改动重启。
- 使用针对性测试优先；全量 acceptance（约20分钟）不再每轮跑。
- 下一轮继续：任务进度流式反馈、独立 executor。