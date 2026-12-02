# AGI 生态闭环 · 第 8 轮：研究决策固化

## 新增

- `docs/RESEARCH_DECISIONS.json/md`：
  - stack：vite+react+typescript；
  - backend：python stdlib api + sqlite；
  - tests / quality gates / deploy；
  - dependency policy：no_auto_install；
  - GitHub 候选与许可证风险；
  - 最近研究笔记；
- 研究决策注入交付 LLM 上下文；
- EXECUTION_PLAN.md 增加“研究决策”章节；
- 交付包携带 RESEARCH_DECISIONS。

## 实机结果

```text
deliver-ts-demo 真实交付：
  DELIV 45.1s PASS
  tech_brief ok official=1 repos=8
  research_decisions ok stack=vite+react+typescript
  backend=python stdlib api + sqlite
  license_risks=4
  RESEARCH_DECISIONS.json 存在
  EXECUTION_PLAN 含研究决策
  最终门 45a9e24b0b526fd8
```

## 测试

```text
test_delivery_research_decisions PASS
test_delivery_tech_brief PASS
test_failure_repair_task PASS
test_failure_review_task PASS
```

## 说明

本轮不重启 App，保留 guard 冷却窗口；代码已提交，下次发布/重启后生效。