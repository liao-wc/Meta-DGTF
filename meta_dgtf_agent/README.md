# Meta-DGTF-Agent（v0.3 骨架）

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核骨架。

## 快速开始

~~~bash
cd D:\Meta-DGTF-Agent
python -m unittest discover -s tests -v
python -m meta_dgtf_agent --goal "如何理解创造与秩序的关系？"
python evals/run_eval.py
~~~

默认 dry-run；真实 LLM 需注入 client，真实工具需注入 ToolRegistry。

## 目录

~~~text
meta_dgtf_agent/
├─ kernel.py         AgentKernel
├─ contracts.py      Agent 契约
├─ scheduler.py      AgentPlan / Budget
├─ state.py          AgentState + checkpoint
├─ guards.py         Guard
├─ memory.py         JsonlMemory
├─ runtime.py        ToolRegistry / DryRunExecutor
├─ executors.py      V2 adapter / LLM / Tool
├─ composer.py       OutputComposer
├─ llm.py            OpenAI-compatible client
├─ sandbox.py        SafeToolRegistry / ToolPermissionPolicy
├─ v2_loader.py      真实 V2StandaloneLayerExecutor 注入
├─ service.py        JSON-in/JSON-out AgentService
├─ adapters/
├─ cli.py
└─ __main__.py

evals/
├─ cases.json
└─ run_eval.py
~~~

## 当前能力

~~~text
AgentKernel：四阶段 / 预算 / 早停 / guard / resume
V2StandaloneExecutorAdapter：V2 execute 适配
V2 loader：可注入真实 V2 executor
LLMStepExecutor：LLM JSON 步骤
OpenAICompatibleClient：真实 LLM client
ToolStepExecutor：工具调用
SafeToolRegistry：allow / deny / approval / budget
OutputComposer：report JSON / Markdown
AgentService：App/DSH 的 JSON 接口
JsonlMemory / EventLog / checkpoint
~~~

## 测试

~~~text
13 tests PASS
dry-run evals：3/3 PASS
~~~

## V2 映射

| V2 | Agent Kernel |
|---|---|
| V2ExecutionPlane | AgentKernel |
| RoundScheduler | Budget + step loop |
| V2StandaloneLayerExecutor | V2StandaloneExecutorAdapter + v2_loader |
| V1LayerAdapter | 不进入 Agent |
| PromptGuards | Guard |
| V2AnswerComposer | OutputComposer |
| runtime.py | ToolRegistry / ToolStepExecutor |
| v2_playbook.py | Memory / Skill |
| external_validation | Guard / Evidence |
| checkpoint | AgentState.save/load |

## 边界

~~~text
不是通用 Agent 产品
不自动执行危险工具
不绕过人工确认
默认四阶段是 DGTF 认知骨架
dry-run 不是真实推理
真实 V2/LLM 需要注入 client/executor
~~~
