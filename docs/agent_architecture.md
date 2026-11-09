# Meta-DGTF-Agent 架构骨架

```text
Agent CLI / App / DSH
        ↓
AgentKernel（调度 + budget + checkpoint）
        ↓
AgentPlan（四阶段：0 / 1 / both / all）
        ↓
StepExecutor（当前 DryRun；下一步接 V2StandaloneLayerExecutor）
        ↓
Guard → Memory → EventLog → Checkpoint
```

## V2 复用边界

```text
复用：
  ExecutionPlane 的调度思想
  RoundScheduler 的位置
  checkpoint / resume
  guard / self-check / carry
  memory / playbook
  external validation 的位置

不直接复用：
  V1 preflight
  V1 _run_layer
  V1 主链
  DGTF App 展示
  全部领域 prompt
```

## 下一阶段接口

1. `V2StandaloneExecutorAdapter`
   - 把 V2 standalone 的 execute(entry, rounds) 映射成 StepExecutor。
2. `LLMStepExecutor`
   - 用真实 LLM 执行观察/研究/对撞/整合。
3. `ToolStepExecutor`
   - 允许步骤调用 ToolRegistry，记录 audit。
4. `HumanApprovalGuard`
   - 危险工具调用前阻塞，进入人工确认。
5. `OutputComposer`
   - 从 outcomes/carry/evidence 生成最终答案与行动清单。
