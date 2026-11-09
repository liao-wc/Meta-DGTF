# Meta-DGTF-Agent（v0.5 骨架）

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核骨架。

## 快速开始

~~~bash
cd D:\Meta-DGTF-Agent
python -m unittest discover -s tests -v
python -m meta_dgtf_agent --goal "如何理解创造与秩序的关系？"
python evals/run_eval.py
python -m meta_dgtf_agent --serve --port 8790
~~~

## 当前模块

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
├─ server.py         HTTP 服务：/health /run /resume /report
├─ adapters/
├─ cli.py
└─ __main__.py
~~~

## 真实 V2 冒烟

~~~bash
set DGTF_SMOKE_LIVE=1
python scripts/smoke_v2_executor.py
~~~

已验证链路：

~~~text
V2LLM
→ V2StandaloneLayerExecutor
→ execute("0", 1, ctx)
→ 5 calls / 4,769 tokens
→ 返回 rendered / candidates / guard / self_check
~~~

注意：当前 V2 native 路径（use_v1_prompts=False）会触发
NATIVE_PROMPTS 未定义；可用路径是默认
use_v1_prompts=True（V2 prompt port）。

## App/DSH 入口

~~~bash
python -m meta_dgtf_agent --serve --host 127.0.0.1 --port 8790
~~~

接口：

~~~text
GET  /health
GET  /report
POST /run      {"question": "..."}
POST /resume   {"question": "..."}
~~~

可选令牌：

~~~text
DGTF_AGENT_TOKEN
Header: X-Agent-Token
~~~

## 测试

~~~text
15 tests PASS
dry-run evals：3/3 PASS
真实 V2 smoke：PASS（5 calls / 4,769 tokens）
~~~

## 边界

~~~text
不是通用 Agent 产品
不自动执行危险工具
不绕过人工确认
默认四阶段是 DGTF 认知骨架
dry-run 不是真实推理
真实 V2/LLM 需要注入 client/executor
~~~
