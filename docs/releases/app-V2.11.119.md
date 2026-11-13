# App V2.11.119 发布说明

日期：2026-11-13
主题：Super Agent 动态协调器

## 改动

- 新增协调器快照：
  - current_max / recommended_max；
  - 本地 active / queued；
  - running_by_kind；
  - stale_running；
  - team_pending / team_stale；
  - DSH running；
  - ticket leases；
  - p50 / p95 / success_rate。
- watchdog 动态调节本地并发：
  - DSH >= 5 → 1；
  - DSH >= 3 → 2；
  - 否则 min(max, 3)；
  - 无活跃本地/团队任务才调整；
  - 60 秒冷却。
- 陈旧团队 submitting 行自动 recover，不计入 busy。
- 新增接口：
  - GET /api/super_agent/coordinator
  - POST /api/super_agent/coordinator/tune
  - POST /api/super_agent/coordinator/config
- 新增验收脚本 super_agent_coordinator_check.py。

## 验证

- coordinator 专项 PASS；
- ui_contract 含 coordinator 接口 PASS；
- runtime PASS；
- 全量 14 套脚本已扩展，但本轮单次执行窗口在 10 分钟处超时，
  未拿到最终汇总；此前 13 套完整运行 13/13 PASS。

版本号 2.11.118 → 2.11.119，缓存标记 2.11.119-coordinator。
