# AGI 生态闭环 · 第 6 轮：自愈触发 + Tech Brief + DSH/MCP trace

## 新增

- `生态体检` 发现 degraded 时自动触发安全修复；
- 修复后重新生成生态图；
- 每次交付生成 `docs/TECH_BRIEF.md`：
  - 官方文档链接；
  - GitHub 候选；
  - 最近研究笔记；
  - 不自动安装依赖/云默认关闭约束；
- Tech Brief 注入交付 LLM 上下文；
- DSH 节点更名 DSH / MCP runtime；
- DSH 深度探测写入 agent trace (dsh_probe)。

## 实机结果

```text
生态体检：degraded 65/100
自动安全修复：True，执行 4 项

真实交付 deliver-ts-demo：
  45.3s PASS
  tech_scan 8 candidates
  tech_brief ok official=1 repos=8
  TECH_BRIEF.md exists
  最终门 027939d068e5e2e0
```

## 测试

```text
test_delivery_tech_brief PASS
test_failure_review_task PASS
test_research_answer_task PASS
test_ecosystem_* PASS
```

## 说明

- 生态图当前 degraded 主要因 guard 的 app_restart_hot；
- 自动修复只执行安全动作，不重启应用、不发布云。