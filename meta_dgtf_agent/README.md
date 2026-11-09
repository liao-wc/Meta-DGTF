# Meta-DGTF-Agent（v0.8 骨架）

从 V2 完全体（commit 3a9241c）抽取的 Agent 认知内核骨架。

## 快速开始

~~~bash
cd D:\Meta-DGTF-Agent
python -m unittest discover -s tests -v
python -m meta_dgtf_agent --goal "如何理解创造与秩序的关系？"
python evals/run_eval.py
python -m meta_dgtf_agent --serve --port 8790
~~~

浏览器打开：

~~~text
http://127.0.0.1:8790/
~~~

页面：

~~~text
目标输入
四阶段灯 0 / 1 / both / all
异步 submit / 实时轮询
当前步骤灯变蓝
run / resume
report JSON
~~~

## 真实 V2 冒烟

~~~bash
set DGTF_SMOKE_LIVE=1
python scripts/smoke_v2_executor.py
python scripts/smoke_agent_v2.py
~~~

已验证：

~~~text
V2 native 单层：1 call / 296 tokens
V2 prompt port 单层：5 calls / 4,769 tokens
AgentKernel + V2 四阶段：4 calls / 1,100 tokens
~~~

## 当前模块

~~~text
meta_dgtf_agent/
├─ kernel.py         AgentKernel（含 on_step 回调）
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
├─ jobs.py           异步 Job 管理器
├─ server.py         HTTP + Web UI
├─ web/index.html    Agent 异步页面
├─ adapters/
├─ cli.py
└─ __main__.py
~~~

## HTTP / Web 接口

~~~text
GET  /
GET  /health
GET  /report
GET  /jobs
GET  /jobs/<id>
POST /run      {"question": "..."}
POST /resume   {"question": "..."}
POST /jobs     {"question": "..."}  → 202 job_id
~~~

可选令牌：

~~~text
DGTF_AGENT_TOKEN
Header: X-Agent-Token
Query:  ?t=...
~~~

## 测试

~~~text
18 tests PASS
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
真实 V2/LLM 需要注入 client/executor
~~~
