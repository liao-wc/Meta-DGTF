# 新目标第21轮：21域覆盖周期化

## 实现

- autopilot 每3600s 运行 project_learning_coverage.py。
- coverage/gaps 自动刷新，供学习快照与规则消费。
- autopilot status 暴露 last_project_coverage。
- 新增 action=project_coverage。
- App 2.16.255。

## 冷启动修复

- 首轮 action 在 App 冷启动时误记6个假缺口（health_warming/coverage warming）。
- 脚本增加 health/coverage 就绪等待，忽略 health_warming 瞬态。
- 复测：coverage 20/21，唯一缺口 dsh_mcp，health=[]。

## 结论

- 21域项目覆盖已进入周期自动采集。