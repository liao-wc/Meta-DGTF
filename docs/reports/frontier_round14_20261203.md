# 前沿路线 · 第 14 轮：目标驱动执行环

## 前沿检索

- Ralph Orchestrator：循环执行直到完成/限次；
- ntasker：看板任务被执行器领取；
- 结论：目标板需要 run loop + 回写状态。

## 新能力

```text
run_goal_loop：领取 active 目标 → 逐步 agent 执行 → 回写 done/blocked
App API：/api/agent/goals?action=run&id=
本地任务：执行目标 <id>
```

## 阶段评测

```text
模块级：2 步目标（版本/pending）→ done，2 runs 均 ok
App API：1 步目标 pending → done
工具数 36
```

## 环境

```text
APP 2.16.459
warnings=[]
pending=0
余额 ¥6.87
```