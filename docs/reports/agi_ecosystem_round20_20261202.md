# AGI 生态闭环 · 第 20 轮：交付前全网研究

## 新增

- `_delivery_web_brief`：
  - 从需求/栈提取关键词；
  - DeepSeek Search（有 key 时）检索；
  - DeepSeek Fetch / Tavily Extract 抓取前 2 页；
  - 生成 docs/WEB_RESEARCH.json/md；
- 注入交付 LLM 上下文；
- EXECUTION_PLAN.md 增加“全网研究”；
- 交付包携带 WEB_RESEARCH。

## 真实交付

```text
deliver-ts-demo：
  DELIV 139.3s PASS
  web_research：engine=deepseek_search
    query=vite typescript api best practices official
    results=5 pages=2
  tech_brief/research_decisions 全 PASS
  WEB_RESEARCH.md 存在
  最终门 4984e6943f52e686
```

## 测试

```text
test_delivery_web_brief PASS
9 passed（failure/web/decisions/dependency/iteration）
```