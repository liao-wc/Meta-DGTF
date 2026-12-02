# AGI 生态闭环 · 第 1 轮：研究驱动的生态图

## 前沿检索依据

- Letta：记忆/上下文管理是 agent harness 的核心，不是可插拔插件；
  https://www.letta.com/blog/why-memory-isnt-a-plugin/
- OpenTelemetry AI Observability：用统一 trace 串联 API → RAG → LLM → MCP → agent loop；
  https://zenodo.org/records/24371227
- FORGE：无权重更新、通过群体广播自进化 agent memory；
  https://dl.acm.org/doi/10.1145/3786335.3813155
- LangGraph 多 agent 编排：显式状态图；
  https://www.educative.io/newsletter/cloud/multi-agent-collaboration-with-bedrock-and-langchain

## 本轮落地

- 新增 `dgtf_super_agent/src/ecosystem.py`；
- 节点：App、autonomy、guard、0.5B、shim、35B、4B、BGE、LoDeDB、DSH、memory、delivery、tech_radar、research；
- 边：app→autonomy→guard/model、shim→0.5B、delivery→radar→research、guard→delivery 等；
- 动态平衡分 + critical 节点判定；
- 生成 docs/ECOSYSTEM_GRAPH.json / .md；
- 新对话任务：`生态体检`；
- 交付后写 `dgtf_memory/learning/lessons.jsonl`；
- 交付 LLM 上下文注入生态 brief + 最近交付经验。

## 实机结果

```text
生态体检：balanced 86/100
节点 12/14 ok，critical_ok=True，pending=0
guard_ok=True anomalies=['app_flapping','external_automation_action']
离线：dsh；降级：guard
证据：docs/ECOSYSTEM_GRAPH.json / .md
```

## 测试

```text
test_ecosystem_graph_and_brief PASS
test_ecosystem_task PASS
test_autonomous_delivery_v1 PASS
```

## 下一步

- 对话复杂问题研究优先（research-first chat）；
- 引入 trace 记录每步 research/act/verify；
- 生态异常自动生成闭环修复任务；
- 将 MCP/DSH 节点纳入统一可观测。