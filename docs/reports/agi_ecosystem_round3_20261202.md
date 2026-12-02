# AGI 生态闭环 · 第 3 轮：trace/研究记忆/闭环修复

## 新增

- 生态图新增节点：traces、research_notes；
- 边：research→traces、research→research_notes、delivery→traces；
- 研究回答写入 `learning/research_notes.jsonl`；
- 新对话任务：`生态修复` / `闭环修复`；
- 修复任务输出安全动作计划，写入 `learning/repairs.jsonl` 与 agent trace；
- 不可逆动作保持人工门。

## 实机结果

```text
生态图：81/100 balanced
节点：13/16 ok，critical_ok=True，pending=0
离线：dsh；降级：guard / research_notes

生态修复：
  app_flapping → 冷却，禁止继续重启
  external_automation_action → 人工复核
  证据：docs/reports/ecosystem_repair_20261202_212236.md
```

## 测试

```text
test_ecosystem_repair_task PASS
```

## 下一步

- 安全动作自动执行（仅冷却/刷新证据）；
- 官方文档 + GitHub 双源检索；
- 研究笔记影响任务规划与模板选择。