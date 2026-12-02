# AGI 生态闭环 · 第 14 轮：研究记忆反哺新回答

## 新增

- 研究回答读取最近 research_notes（3 条）；
- 历史问题/候选注入 research LLM；
- 减少重复检索、复用既有结论；
- 当前问题仍会重新检索 GitHub + 官方文档。

## 实机验证

```text
历史研究：
  React 和 Vite 最佳实践
  Vite 适合什么项目

新问题：Python 和 FastAPI 最佳实践
  RESEARCH_OK True ITEMS 6

生态体检：degraded 65/100
  critical_ok=True pending=0
  anomalies=['app_restart_hot','external_automation_action']
  自动安全修复 4 项
```

## 说明

- app_restart_hot 需要 1h 冷却窗口；
- 本轮未重启 App，继续用热加载。