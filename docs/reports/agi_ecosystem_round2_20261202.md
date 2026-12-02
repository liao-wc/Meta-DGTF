# AGI 生态闭环 · 第 2 轮：研究优先进对话

## 实现

- `研究回答：<问题>` 与自动技术问题触发；
- 自动提取英文技术关键词（中文整句不适合 GitHub 查询）；
- GitHub 检索候选 → remote LLM 综合回答；
- 回答区分事实/推断、给选型建议/风险/下一步；
- 引用 GitHub URL；
- 写入 `dgtf_memory/agent_traces/events.jsonl`；
- `can_local_task` 识别研究/生态/迭代命令。

## 真实证据

```text
问题：2026 年 React 和 Vite 的最佳实践是什么
GitHub 候选：6 个
回答：选型建议 + 风险（Plane AGPL 提醒）+ 参考链接
trace: research_answer ok=true items=6
```

## 测试

```text
test_research_answer_task PASS
  explicit + auto 触发
```

## 下一步

- 将 trace 纳入生态图/可观测节点；
- 官方文档检索与 GitHub 双源；
- 研究结果写入长期记忆并影响任务规划。