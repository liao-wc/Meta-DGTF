# App V2.11.129 发布说明

日期：2026-11-13
主题：团队真实写入验收与暂停目标自动恢复

## 改动

- 团队验收不再只读：
  - 要求子会话真实创建 team_full_access_probe_*.txt；
  - 内容 team-full-access-ok；
  - 验证 children_done>=2 且无降级；
  - 团队派发前对每个子会话显式应用 danger-full-access。
- 暂停目标平台侧自动恢复：
  - 新增 _sa_goal_resume_all_sessions()；
  - 对 main / children / current 逐会话发送 /goal resume；
  - 新增 POST /api/super_agent/goal/resume_all；
  - watchdog 检测主目标 paused 时自动恢复（60s 冷却）。
- 保留子会话不注入目标上下文策略：
  - 子会话不再被要求 resume；
  - 恢复由平台侧统一执行。

## 验证

团队真实写入：

children_done = 2
fallback = null
团队生产验收通过
team_full_access_write = PASS

目标恢复：

子3 /goal pause 后
POST /api/super_agent/goal/resume_all
sessions = 13
resumed = 1
子3 恢复 active / armed

当前工作区已创建：

team_full_access_probe_1794577651.txt
team_full_access_probe_1794577827.txt

内容均为 team-full-access-ok。

版本号 2.11.128 → 2.11.129，缓存标记 2.11.129-team-real-write-goal-autoresume。
