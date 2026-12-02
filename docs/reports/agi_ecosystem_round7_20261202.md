# AGI 生态闭环 · 第 7 轮：失败教训转修复提案

## 新增

- `失败修复 projects/<name>`：
  - 读取 lessons.jsonl 最近失败；
  - 提取 failed_stages；
  - 自动生成修复反馈并创建产品迭代门；
  - 人类 `确认迭代 <gate>` 后才交付；
- EXECUTION_PLAN.md 增加“研究依据”，引用 Tech Brief；
- 失败复盘/失败修复均不自动绕过人类门。

## 测试

```text
test_failure_repair_task PASS
  lessons 失败 → iteration_draft + gate
test_failure_review_task PASS
test_delivery_tech_brief PASS
```

## 闭环

```text
交付失败 → lessons.jsonl
失败复盘 → 报告/建议
失败修复 → 修复提案 + 迭代门
确认迭代 → 自主交付 → 质量门/E2E
```

## 说明

- 失败修复只生成迭代门，不自动改代码；
- 外部云/不可逆动作仍人工。