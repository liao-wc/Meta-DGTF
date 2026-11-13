# App V2.11.153 发布说明

日期：2026-11-14
主题：团队综合真实验收通过

## 结果

team_aggregation 通过：

children_done = 3
fallback = null
elapsed_s = 84.8
source_count = 3
llm_source = super_agent_key

答案覆盖三个角度：

- 架构：审批即拒绝的 fail-closed 契约；
- 测试：拒绝路径与策略矩阵用例；
- 发布：破坏性变更灰度与回滚。

## 关键修复链

1. 团队子会话本地 DSH RPC，不再发到主会话；
2. 团队任务使用全新子会话，消除旧上下文污染；
3. DSH 恢复时活跃团队任务重排队，不再误杀；
4. 团队队列心跳，避免派发阶段误判 stale。

版本号 2.11.152 → 2.11.153，缓存标记 2.11.153-team-real-gate。
