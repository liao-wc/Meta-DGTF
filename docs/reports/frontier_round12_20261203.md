# 前沿路线 · 第 12 轮：Episode 轨迹记忆

## 前沿检索

- AMA-Bench：真实 agent 记忆是状态/动作/观察/工具输出轨迹；
- AriGraph：episodic↔semantic 双层记忆；
- 结论：先落轨迹，再谈语义记忆。

## 新能力

```text
agent_episodes：question + steps(tool/args/ok) + answer
recall_episodes：按关键词/中文重合召回
App API：/api/agent/loop/episodes?q=
agent_loop 启动时注入相关过往轨迹
```

## 阶段评测

```text
先执行：当前 App 版本和 pending
再问：上次记录的 App 版本是多少？
回答：2.16.455（记忆）+ 当前 2.16.456（新工具）
步骤：1
```

## 环境

```text
APP 2.16.456
warnings=[]
pending=0
余额 ¥7.21
```