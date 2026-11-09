# App 2.4.28（2026-11-10，PATCH · 统计趋势分析）

## 主题

统计面板增加活跃天、最佳日、单次完成成本。

## 改动

- /api/agent/stats 新增 active_days/best_day/cost_per_done。
- App 显示 活跃天/最佳日。
- 与 trend/cost 联动。

## 验证

- stats 分析字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除分析字段；缓存串回退 2.4.27。
