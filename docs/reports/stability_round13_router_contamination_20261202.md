# 第13轮：主会话污染根治 + 快速远程总调度 + 多轮记忆

## 真实事故

App 工具任务返回旧「巡检报告」（答非所问）。
根因：DSH 专用会话创建失败时，App 本地对话回退到**主 DSH 会话**，
即当前开发对话，历史全被带入；任务从旧消息里取答案。

## 根治

- 禁止 App 本地对话回退主会话（resolver allow_main=False）。
- `/api/agent/local/bind` 也不再回退主会话；已有 main 绑定时强制换独立会话。
- DSH 会话解析延迟到 worker：纯对话/本地快路不需要它，创建失败不再提前判死任务。
- 本地安全执行快路：
  - python -c "print(纯算术表达式)" 用 AST 白名单求值，不启子进程；
  - 读文件/标题/行号/行数/列目录继续 sa_tool/local_fs。

## 总调度层真实远程路由

- 发现走 backend_dispatch 会自动开思考/系统提示，路由 8–15s。
- 改为直连 remote 客户端 + max_tokens=8 + thinking=disabled：
  路由 0.5–0.8s。
- 决策日志实证：
  planner=remote，692ms，route=task，tools=["dsh_agent"]。

## 真实 E2E

- 多轮记忆：
  T1 请记住代号蓝鲸七号 → 收到；
  T2 我的代号是什么 → 蓝鲸七号（PASS）。
- 本地执行任务：
  「运行 python -c print(1+1) 并只回答数字」→ 3.8s，
  executor=sa_tool，backend=local_exec，结果 2（正确），未触碰 DSH。
- 纯对话：sa_direct/remote。
- SA 全套：908 passed / 1 skipped / 0 failed。
- fast_gate 42/42 PASS；App 2.16.320；health=[]；余额 ¥20.88。

## 已知边界

- 主 DSH 忙碌时独立会话创建可能失败（bind 返回502）；
  常见本地任务已走快路，复杂 DSH 任务需等通道空闲。
- 下一轮：独立执行队列/SA 原生 executor，彻底摆脱对主 DSH 的依赖。