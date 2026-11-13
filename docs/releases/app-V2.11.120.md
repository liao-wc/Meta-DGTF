# App V2.11.120 发布说明

日期：2026-11-13
主题：团队多结果综合与 Super Agent KEY 综合

## 改动

- unify_super_agent 保留精确回复快速路径；
- 子会话答案不同且本地模型不可用时：
  - 优先使用 Super_Agent_API_KEY 做远程综合；
  - 远程失败则输出每个子结果 + 最长结论；
  - governance 标记 aggregation=multi_result 或 llm_source=super_agent_key；
- 禁止静默丢弃子会话结果。

## 验证

团队专项：

children_done = 3
status = done
answer = Super Agent 统一输出：团队生产验收通过

精确回复任务仍保留原文，不被本地模型改写。

版本号 2.11.119 → 2.11.120，缓存标记 2.11.120-team-aggregation。
