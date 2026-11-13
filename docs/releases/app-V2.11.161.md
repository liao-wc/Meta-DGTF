# App V2.11.161 发布说明

日期：2026-11-14
主题：团队角度分工修复综合质量

## 问题

team_aggregation 已真实执行 3 个子会话，但最终答案跑偏、架构/测试/发布覆盖为 false。

## 修复

当任务同时包含：

架构 / 测试 / 发布

时：

- 强制扇出 3 路子会话；
- 每个子会话只负责一个角度；
- 子任务显式标注“本轮只负责 X 角度”；
- 统一综合时三角度自然齐全。

## 验证

team_aggregation 复测：

team_agg.done = PASS
children_done = 2
fallback = null
elapsed_s = 321.4
angle_coverage = PASS
real_children = PASS
sources = PASS（2 路）
llm_source = super_agent_key

答案覆盖架构/测试/发布三角度。

版本号 2.11.160 → 2.11.161，缓存标记 2.11.161-team-angles。
