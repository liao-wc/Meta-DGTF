# Meta-DGTF-Agent（v1.0 客户端闭环）

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核。

## 快速开始

~~~bash
cd D:\Meta-DGTF-Agent
python -m unittest discover -s tests -v
python -m meta_dgtf_agent --goal "如何理解创造与秩序的关系？"
python evals/run_eval.py
python -m meta_dgtf_agent --serve --port 8790
~~~

浏览器：

~~~text
http://127.0.0.1:8790/
~~~

## 真实 V2

~~~bash
set DGTF_ENV_ROOT=D:\Meta-DGTF-道生三阶模型
python -m meta_dgtf_agent --serve --backend v2 --port 8790
~~~

## DSH/App 客户端

~~~bash
python scripts/agent_client.py --url http://127.0.0.1:8790 \
  --question "如何理解创造与秩序的关系？"
~~~

Python：

~~~python
from meta_dgtf_agent.client import AgentClient

c = AgentClient("http://127.0.0.1:8790")
job = c.run("问题")
print(job["report"])
~~~

## 当前模块

~~~text
meta_dgtf_agent/
├─ kernel.py         AgentKernel（on_step）
├─ contracts.py      Agent 契约
├─ scheduler.py      AgentPlan / Budget
├─ state.py          AgentState + checkpoint
├─ guards.py         Guard
├─ memory.py         JsonlMemory
├─ runtime.py        ToolRegistry / DryRunExecutor
├─ executors.py      V2 / LLM / Tool
├─ composer.py       OutputComposer
├─ llm.py            OpenAI-compatible client
├─ sandbox.py        SafeToolRegistry / ToolPermissionPolicy
├─ v2_loader.py      真实 V2StandaloneLayerExecutor
├─ runtime_factory.py dry/v2 装配
├─ service.py        AgentService
├─ jobs.py           异步 Job
├─ server.py         HTTP + Web
├─ client.py         DSH/App 客户端
├─ web/index.html    异步页面
├─ adapters/
├─ cli.py
└─ __main__.py
~~~

## HTTP

~~~text
GET  /health
GET  /report
GET  /jobs
GET  /jobs/<id>
POST /run
POST /resume
POST /jobs
~~~

## 测试

~~~text
19 tests PASS
dry-run evals：3/3 PASS
真实 V2 单层：PASS
真实 Agent + V2 四阶段：PASS
~~~

## 边界

~~~text
不是通用 Agent 产品
不自动执行危险工具
不绕过人工确认
默认四阶段是 DGTF 认知骨架
dry-run 不是真实推理
真实 V2 需要 DGTF_ENV_ROOT 下的 API key
~~~
