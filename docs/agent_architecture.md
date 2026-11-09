# Meta-DGTF-Agent 架构骨架

~~~text
Agent CLI / App / DSH
        ↓
AgentKernel（调度 + budget + checkpoint）
        ↓
AgentPlan（四阶段：0 / 1 / both / all）
        ↓
StepExecutor
  ├─ V2StandaloneExecutorAdapter（实际 V2 execute）
  ├─ LLMStepExecutor（真实 LLM）
  └─ ToolStepExecutor（工具 + 审批位）
        ↓
Guard → Memory → EventLog → Checkpoint → OutputComposer
~~~

## 已接接口

~~~text
V2StandaloneExecutorAdapter.execute(step, state)
  → V2.execute(entry, rounds, ctx)
  → StepResult

LLMStepExecutor.execute(step, state)
  → client.complete(system, user, json_mode=True)
  → JSON → StepResult

ToolStepExecutor.execute(step, state)
  → ToolRegistry.call()
  → StepResult（危险工具 approval_required）
~~~

## 下一阶段

1. 真实 V2 LLM/executor 注入
2. 工具权限沙箱与人工审批通道
3. App/DSH 入口
4. 长任务 resume 与多 Agent
5. Agent 评测集
