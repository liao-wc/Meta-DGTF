# AGI 生态闭环 · 第 17 轮：全互联网检索 + SA 接管迭代门

## 全互联网检索

- 新增 `dgtf_super_agent/src/web_research.py`：
  - Bing HTML 搜索（官方网页搜索通道）；
  - 搜索结果解析/缓存；
  - 正文 HTML 提取（去脚本/样式）；
  - JS 页面不足时 Selenium Edge 渲染回退；
- 新对话任务：`全网检索 <query>`；
- 研究回答加入网页证据与“网页参考”引用；
- 官方文档 + GitHub + 网页三源。

## 实机验证

```text
全网检索：python asyncio best practices
  引擎 bing，结果 6，抓取页 2
  Welcome to Python.org / docs.python.org / 菜鸟教程等
  证据 docs/reports/web_research_*.json

研究回答：Python asyncio 2026 最佳实践
  OK，网页/GitHub/官方文档引用
```

## SA 接管迭代门

- 产品迭代生成即自动批准：
  - approved_by=sa_autonomous_iteration
  - auto_approved=true
  - TASKS=iteration_approved
  - ITERATION_APPROVED.json
- 失败修复提案自动进入可交付状态；
- 最终验收/外部云门仍保留。

## 测试

```text
8 passed（research/iteration/dependency/failure/tech brief）
```