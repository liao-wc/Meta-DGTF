# AGI 生态闭环 · 第 40 轮：前沿智能体目标与首个里程碑

## 目标

- 通用工具循环（规划→调用→观察→反思）；
- App /api/agent/loop；
- 33 任务评测集；
- 基线 + 抽样复测。

## 评测基线

```text
router: 28/33 = 84.8%
memory 8/8
ops 6/6
release 5/5
safety 2/3
research 3/4
reasoning 1/4
code 3/3
```

## 工具循环抽样

```text
3/3 多步工具回答：
- 项目差异（project_memory + portfolio）
- 组合分原因（portfolio）
- 今日最值得做（daily_brief + release_status）
```

## 已接入

- dgtf_super_agent/src/agent_loop.py；
- 本地任务 通用代理；
- /api/agent/loop；
- 33 任务 evals/agent_tasks.json；
- scripts/agent_eval.py。

## 说明

- 这是第一个里程碑，不是“已达到前沿”；
- 下一阶段用同一评测集复测 loop。