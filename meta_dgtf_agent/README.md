# Meta-DGTF-Agent（v0.2 骨架）

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核骨架。

## 快速开始

~~~bash
cd D:\Meta-DGTF-Agent
python -m unittest discover -s tests -v
python -m meta_dgtf_agent --goal "如何理解创造与秩序的关系？"
~~~

默认 dry-run，只验证调度、checkpoint、guard、memory、tool 链路，不调用 LLM。

## 目录

~~~text
meta_dgtf_agent/
├─ contracts.py      Agent 契约
├─ scheduler.py      AgentPlan / Budget
├─ state.py          AgentState + JSON checkpoint
├─ kernel.py         AgentKernel 主循环
├─ guards.py         BasicGuard / EvidenceGuard
├─ memory.py         JsonlMemory
├─ runtime.py        ToolRegistry / DryRunExecutor
├─ executors.py      V2 adapter / LLM executor / Tool executor
├─ composer.py       OutputComposer
├─ adapters/v2_plane.py  V2 骨架映射
├─ cli.py
└─ __main__.py
~~~

## 当前能力

~~~text
AgentKernel：四阶段循环 / 预算 / 早停 / guard / resume
V2StandaloneExecutorAdapter：接 V2 execute(entry, rounds, ctx)
LLMStepExecutor：LLM JSON 步骤执行
ToolStepExecutor：工具调用 + 危险工具审批位
OutputComposer：report JSON / Markdown
JsonlMemory / EventLog / checkpoint
~~~

## V2 映射

| V2 | Agent Kernel |
|---|---|
| V2ExecutionPlane | AgentKernel |
| RoundScheduler | Budget + step loop |
| V2StandaloneLayerExecutor | V2StandaloneExecutorAdapter |
| V1LayerAdapter | 不进入 Agent |
| PromptGuards | Guard |
| V2AnswerComposer | OutputComposer |
| runtime.py | ToolRegistry / ToolStepExecutor |
| v2_playbook.py | Memory / Skill |
| external_validation | Guard / Evidence |
| checkpoint | AgentState.save/load |

## 测试

~~~text
10 tests PASS
~~~

覆盖：

~~~text
四阶段执行 / 早停 / 预算 / resume
V2 execute 适配
LLM JSON 执行
工具调用 / 危险工具审批
OutputComposer
~~~

## 边界

~~~text
不是通用 Agent 产品
不自动执行危险工具
不绕过人工确认
默认四阶段是 DGTF 认知骨架
真实 V2/LLM 运行仍需注入 client/executor
~~~
