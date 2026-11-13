# App V2.11.177 发布说明

日期：2026-11-14
主题：团队子会话等待放宽，修复 team_aggregation 只有单子会话

## 问题

全量 27 套中 team_aggregation 失败：

children_done = 1
source_count = 1

高负载下两个子会话在 300s 内未返回，任务提前综合。

## 修复

- dispatch 行 deadline：600s → 900s；
- DGTF_TEAM_CHILD_TIMEOUT 默认：300s → 600s；
- 保留角度分工与角度补齐逻辑。

## 验证

team_aggregation 复测：

team_agg.done            PASS
children_done = 3
elapsed_s = 262.4
fallback = null
angle_coverage           PASS
real_children            PASS
sources                  PASS（3 路）

版本号 2.11.176 → 2.11.177，缓存标记 2.11.177-team-child-timeout。
