# 产品持续迭代闭环

## 流程

```text
产品迭代 <proj>：<反馈>
  → 读取已批准基线/需求/架构/TASKS
  → 生成迭代文档 + 新任务 I1..In
  → TASKS.baseline_status=iteration_draft
  → 迭代门（待人类确认）
确认迭代 <gate>
  → ITERATION_APPROVED.json
  → TASKS.baseline_status=iteration_approved
自主交付 <proj>
  → 只执行新增 pending 任务
  → DAG/并行/质量/E2E/本地部署/交付包
```

## 安全边界

- 未确认迭代时交付直接返回 `iteration_not_approved`；
- 不覆盖原始 BASELINE_APPROVED；
- 迭代任务保留 iteration gate id；
- 证据：docs/iterations/<gate>.md + TASKS.before.json。

## 真实迭代证据

```text
产品：deliver-ts-demo
反馈：增加一个重置按钮
迭代门确认后自主交付 PASS
I1/I2 任务 PASS，parallel_wave_1
quality 全 PASS：typecheck/test/coverage/E2E
Vitest 7 tests passed
最终门 028c713820dfb52a
包 deliveries/deliver-ts-demo_20261202_205723
```

## 测试

```text
test_product_iteration_gate PASS
  draft 时交付被拒；确认后 approved
```