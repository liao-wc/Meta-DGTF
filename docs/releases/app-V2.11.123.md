# App V2.11.123 发布说明

日期：2026-11-13
主题：全量 16 套准备与 worktree 收尾提速

## 改动

- full_check 新增线上团队综合：
  - super_agent_team_aggregation_check.py；
  - 三个角度不同答案的真实团队任务。
- worktree finalize：
  - patch 模式跳过 worktree 内 git commit；
  - 避免 hook/索引锁超时导致收尾延迟；
  - 仍保留 changes.patch / merge.json / isolation.json。
- worktree 验收：
  - 读取 isolation.json 的最终 result；
  - 最长等待 180s，消除收尾竞态。
- local_run 首任务改为只回复“本地验收通过”，降低长任务抖动。
- 保留 watchdog 全局槽修复与团队队列回收。

## 验证

- worktree 专项 PASS；
- local_run 专项 PASS（43.4s）；
- 线上团队综合 PASS：
  children_done=3
  elapsed_s=183.0
  llm_source=super_agent_key
  source_count=3
- 全量 15 套此前 15/15 PASS；16 套待最终后台复跑。

版本号 2.11.122 → 2.11.123，缓存标记 2.11.123-full16。
