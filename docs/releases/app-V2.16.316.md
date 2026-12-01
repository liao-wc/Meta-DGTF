# Meta-DGTF App V2.16.316

## 总调度层前置

- chat/task/local_tool 统一由 sa_orchestrator 决策。
- 长对话由 remote 规划路由；短对话仍走规则直连。
- 决策日志记录 planner/route/reason/tools/plan。
