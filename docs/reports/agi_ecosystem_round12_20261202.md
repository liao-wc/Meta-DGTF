# AGI 生态闭环 · 第 12 轮：研究决策驱动任务规划

## 新增

- `_augment_tasks_from_decisions`：
  - 后端项目自动补 R1「补齐后端 API 与集成测试」；
  - 无测试任务自动补 R2「补充业务测试与覆盖率」；
  - 任务带 source=research_decisions；
- `research_tasks` stage 记录新增任务；
- 失败修复提案支持：`确认修复 <gate>` / `批准修复 <gate>`。

## 真实交付

```text
deliver-fullstack-obs：
  150s PASS
  research_tasks added ['R1','R2']
  task_R1 PASS（后端 API/集成测试）
  task_R2 PASS（业务测试/覆盖率）
  quality 全 PASS
  最终门 632fd65b7c4be01a
```

## 测试

```text
test_augment_tasks_from_decisions PASS
test_failure_repair_task PASS
test_autonomous_delivery_v1 PASS
```

## 说明

- 任务增强在内存计划中生效，不擅自改原始 TASKS 基线；
- 人类迭代/修复门仍保留。