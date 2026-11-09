# Meta-DGTF-Agent（v0.1 骨架）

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
├─ adapters/v2_plane.py  V2 骨架映射
├─ cli.py
└─ __main__.py
~~~

## V2 映射

| V2 | Agent Kernel |
|---|---|
| V2ExecutionPlane | AgentKernel |
| RoundScheduler | Budget + step loop |
| V2StandaloneLayerExecutor | StepExecutor（待接） |
| V1LayerAdapter | 不进入 Agent |
| PromptGuards | Guard |
| V2AnswerComposer | 预留 OutputComposer |
| runtime.py | ToolRegistry |
| v2_playbook.py | Memory / Skill |
| external_validation | Guard / Evidence |
| checkpoint | AgentState.save/load |

## 边界

~~~text
不是通用 Agent 产品
不自动执行危险工具
不绕过人工确认
默认四阶段是 DGTF 认知骨架
真实 LLM/V2 executor 适配在下一阶段
~~~
