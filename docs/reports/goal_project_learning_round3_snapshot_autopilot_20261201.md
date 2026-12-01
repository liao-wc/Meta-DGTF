# 新目标第3轮：学习快照周期化

## 实现

- autopilot 每1800s 运行 project_learning_snapshot.py。
- 历史 JSONL 自动积累，含 coverage/learning/feedback/iteration delta。
- 新增 action=learning_snapshot。
- autopilot status 暴露 last_learning_snapshot。
- App 2.16.247。

## 实测

- action=learning_snapshot：ok=true，exit=0。
- 历史行数 2 → 4（启动自动1条+手动1条）。
- last_learning_snapshot 有值。
- health warnings=[]。

## 状态

- 项目学习闭环开始周期自动采集。