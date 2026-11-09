# Meta-DGTF-Agent 架构骨架

~~~text
Agent CLI / App / DSH
        ↓
Agent HTTP Service (/run /resume /report)
        ↓
AgentService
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

AgentHTTPServer
  → /health /run /resume /report
~~~

## 下一阶段

1. 真实 LLM smoke
2. 真实 V2 executor 端到端
3. App/DSH 页面接 HTTP 服务
4. 工具审批 UI
5. 长任务 resume / 多 Agent
6. 真实 Agent 评测集
