# App V2.11.143 发布说明

日期：2026-11-14
主题：团队任务使用全新子会话，消除历史上下文污染

## 问题

团队子会话已能真实执行，但 team_aggregation 答案跑偏：

- children_done = 3
- fallback = null
- 但答案讨论目标 paused、探针结果等旧上下文
- 架构/测试/发布角度覆盖缺失

原因是复用了带历史上下文的子会话。

## 修复

团队派发 wanted=["all"] 时：

- 新建 3 个全新子会话；
- 再通过本地 DSH RPC 派发任务；
- 不复用旧子会话历史。

## 验证

- py_compile PASS；
- App health OK；
- team_aggregation 已启动独立进程复测。

版本号 2.11.142 → 2.11.143，缓存标记 2.11.143-team-fresh-children。
