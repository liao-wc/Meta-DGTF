# AGI 生态闭环 · 第 21 轮：官方文档正文进入 Tech Brief

## 新增

- `_delivery_tech_brief` 在联网开启时抓取前 2 个官方文档；
- 使用 DeepSeek Fetch / Tavily Extract / 回退；
- TECH_BRIEF.md 新增“官方文档正文摘录”；
- 仍保留官方链接、GitHub 候选、研究记忆、约束。

## 实机验证

```text
deliver-ts-demo TECH_BRIEF：
  official=1 repos=1
  官方文档正文摘录 True
  抓取引擎 deepseek_fetch True
  LEN 1018
```

## 测试

```text
test_failure_review.py 9 passed
```