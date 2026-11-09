# Agent Evals

当前是 **dry-run 调度评测**，不是 LLM 质量评测。

~~~bash
cd D:\Meta-DGTF-Agent
python evals/run_eval.py
~~~

关注：

~~~text
Agent Kernel 是否完整走完计划
状态是否为 done
步骤数是否符合计划
报告是否可生成
~~~

后续接真实 LLM/工具后，再增加：

~~~text
答案质量
证据引用
工具调用审计
人工接管
~~~

## Team 状态机评测

~~~bash
python evals/run_team_eval.py
~~~

覆盖 no_signal / tension / subroute。
