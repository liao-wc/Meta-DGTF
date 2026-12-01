# Meta-DGTF App V2.16.317

## 总调度层只规划 task

- chat 保持 2s 级直连，不额外等规划。
- task 由 remote 在 ≤4s 内给出路由/工具计划，失败则规则兜底。
