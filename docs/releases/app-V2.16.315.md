# Meta-DGTF App V2.16.315

## SA 总调度决策层

- task/长文本先由 remote 输出 JSON 路由与工具计划。
- 规则兜底；task 绝不降级为 chat。
- 计划注入 DSH prompt；决策记录可查 /api/agent/orchestrator/status。
