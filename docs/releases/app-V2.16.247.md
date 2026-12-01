# Meta-DGTF App V2.16.247

## 项目学习快照周期化

- autopilot 每1800s 运行 project_learning_snapshot.py。
- 覆盖率/学习/反馈/迭代历史自动积累，计算 delta。
- 新增 action=learning_snapshot 手动验收。
- autopilot status 暴露 last_learning_snapshot。
