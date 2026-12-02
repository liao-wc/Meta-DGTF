# 前沿路线 · 第 13 轮：持久目标板

## 前沿检索

- ntasker：看板式任务队列；
- Temporal：durable workflow；
- 结论：长期目标需要持久化 + 步骤状态 + 可恢复。

## 新能力

```text
agent_goals.py：SQLite goals/steps
工具：goal_create / goal_list / goal_update / goal_next
App API：/api/agent/goals?action=list|create|update|next
```

## 阶段评测

```text
create：P5 长期目标验证（步骤A/步骤B）
list：3 个目标
update：step0 done=true
next：返回 active goal
```

## 环境

```text
APP 2.16.457
warnings=[]
pending=0
余额 ¥7.02
```