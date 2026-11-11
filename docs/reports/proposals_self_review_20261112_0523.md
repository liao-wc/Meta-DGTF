# DSH 提案逐条自审与复评报告

时间：2026-11-12T05:23:58+0800
范围：全部 pending 提案

## 汇总

- 审查对象：71（{"closed": 54, "pending": 17}）
- 自动修复候选：0
- 需人工确认：71
- verdict：{"keep_observe": 63, "needs_controlled_eval": 7, "needs_design_review": 1}
- risk：{"low": 63, "medium": 7, "high": 1}

## 高风险 / 需人工确认清单

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-kn-1791d1e464187552 | medium | needs_controlled_eval | 技术知识待复评：Model-Adaptive Assessment for Cost-Efficient Multi-Agent RAG | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-19de22a206dff88e | medium | needs_controlled_eval | 技术知识待复评：DeepSeek开源DeepInfer推理框架，支撑其生产级服务 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-3b989c995a0cebcf | high | needs_design_review | 技术知识待复评：The Context-Aware Data Fabric (CADF): Dynamic Context Pruning for Cost-O | 可落地项涉及代码/主链路改动，当前提案只有方向，没有最小 diff、回滚和 A/B 预算；必须先设计评审，不能直接自动落地 / 人工/DSH 设计评审：给出最小 diff、回滚、对照实验与验收门槛 |
| prop-kn-6388904186a31fbf | medium | needs_controlled_eval | 技术知识待复评：DeepSeek，重大发布！ | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-7f311ef921e1df28 | medium | needs_controlled_eval | 技术知识待复评：PEARL: Performance-Efficient Agentic Retrieval-Augmented Generation Thro | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-8fb1fa6a2720218f | medium | needs_controlled_eval | 技术知识待复评：DeepSeek-V4.1-Flash-1017: Wish-Driven Programming Made Real | DeepSeek A | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-c482b4f65d2526a5 | medium | needs_controlled_eval | 技术知识待复评：DeepSeek | 深度求索 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-d72eebd3d96950d5 | medium | needs_controlled_eval | 技术知识待复评：DeepSeek-V4.1-Flash-1017 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |

## 全部 pending 逐条结果

| ID | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|
| prop-kn-0202fe4c3f3dd620 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Behind EvoMap: Characterizing a Self-Evolving Agent-to-Agent Collaboration Network | S |
| prop-kn-04743b25caac20ea | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：江西發展参考 |
| prop-kn-0495158c569ff08d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek开源Agent架构，想让人少给AI打工 |
| prop-kn-050535d8a5bcc067 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：GitHub - holny/Agent-Harness-Develop-Book: Agent Harness (Loop Engineering) dev guide — comp |
| prop-kn-06aadf755dc91c24 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：<table><tr><td>机制</td><td>做法</td><td>频率</td><td>记录字段</td></tr><tr><td>周复盘</td><td>每周固定30 分钟过 |
| prop-kn-0defd489ecbadb84 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Evolve as a Team: Collaborative Self-Evolution for LLM-based Multi-Agent Systems | Sem |
| prop-kn-107fc5a156497b08 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：@gm-hz/dsh-dag-workflow - ⚠️ |
| prop-kn-1159c94b22ba1053 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：台湾历史建筑保护活化经验及其启示——以台湾“老房子文化运动”为例 |
| prop-kn-118fa57825571856 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：UniGuard: Multi-View Guardrail Learning for Cross-Interface Safety Generalization |
| prop-kn-1563db8c4702c4a9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Harness²: Propose-Probe-Compose for Recursive Agent Harness |
| prop-kn-1791d1e464187552 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：Model-Adaptive Assessment for Cost-Efficient Multi-Agent RAG |
| prop-kn-17defb0b6f277553 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness官宣建设插件市场-AET-电子技术应用 |
| prop-kn-19de22a206dff88e | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek开源DeepInfer推理框架，支撑其生产级服务 |
| prop-kn-1e4b2dcd1a358401 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness 设计解析：从 Agent Harness 的六个关键决策讲起 |
| prop-kn-25cfcb9e48c16c84 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：scientific-eval-environments/zh/works/co-evolution-agentic-systems-survey.md at main · yuema |
| prop-kn-268ca325636e21f9 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：常州市档案馆 |
| prop-kn-276bef8def1af503 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：显示此3DPCB翘曲应用实例输出 |
| prop-kn-2a7cdff98943706c | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：策略1：利用长江大保护创造的大好机遇和补偿资金，过去子湖泊“点 |
| prop-kn-3161b465d3cd9c31 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Training the Whole Agent, Not Just the Model |
| prop-kn-3b989c995a0cebcf | closed | agent_daemon_knowledge | actionable | high | needs_design_review | 否 | 技术知识待复评：The Context-Aware Data Fabric (CADF): Dynamic Context Pruning for Cost-Optimized Agentic AI  |
| prop-kn-3e215bcf6ebdec31 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Super-agent：从单 Session 到持续运行的 Agent 系统 |
| prop-kn-40a9137e98fabc44 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：WebWorld: Browser as a World Model for Web Code Self-Improvement |
| prop-kn-40d834ab47676d14 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：F-PoT: Algorithm-Hardware Co-Design for Ultra-Low-Bit Power-of-Two Transformer Quantization  |
| prop-kn-452d72c0428d12c9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：预测题误判事实题的修复 |
| prop-kn-4909846a4d7535a4 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：VISTA: Verified Belief-Centric LLM Agents for Safe Network Management |
| prop-kn-51a3cf80cc4e2259 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：HiVA: Self-organized Hierarchical Variable Agent via Goal-driven Semantic-Topological Evolut |
| prop-kn-5a3e6daccb9200b1 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：5.1 评估 MBT 部署 |
| prop-kn-5d46e1a2c391734d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布创作者模式，下一代大模型计划基于华为昇腾芯片预训练 |
| prop-kn-5fdd0a5cd62b94f3 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Table 7 from Evolve as a Team: Collaborative Self-Evolution for LLM-based Multi-Agent System |
| prop-kn-5fe06a7440a96bbd | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：README.md · Neil/neil-skills - Gitee.com - - 触发模式 A（默认 / AI 主动）：仅在两个临界点同时满足才建议——① 上下文即将耗尽（连续 |
| prop-kn-6388904186a31fbf | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek，重大发布！ |
| prop-kn-66080eeb11e5ad74 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：SCOPE: Compiling Natural-Language Policies into Neurosymbolic Predicate Programs |
| prop-kn-67c134b0f6d09501 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：What Coding Agents Leave Unsaid: Measuring Task-State Gaps Between Execution and Reports |
| prop-kn-6b55cc2224e4178e | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：deepseek-harness/.agents/notes/implemented/architecture/2026-06-21-bounded-llm-request-recov |
| prop-kn-6b7853eb8320f3cc | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Release v0.2.1-rc.1 · deepseek-ai/deepseek-harness |
| prop-kn-6f9b7426c959757b | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Figure 8 from SAGE: Multi-Agent Self-Evolution for LLM Reasoning | Semantic Scholar - SAGE:  |
| prop-kn-729b13b47542a3ad | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：照镜子正衣冠 洗洗澡 治治病 |
| prop-kn-75b78bf87aa636ef | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：A Survey of Self-Evolving Agents: On Path to Artificial Super Intelligence |
| prop-kn-7f311ef921e1df28 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：PEARL: Performance-Efficient Agentic Retrieval-Augmented Generation Through Learned Orchestr |
| prop-kn-80173681f1f82874 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek 让 AI 自己指挥 AI 修 Bug 了，测试人该慌还是该上？ |
| prop-kn-87e5979dd1511f26 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：技术知识待复评 |
| prop-kn-8831bf2a81bcc48d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：RIPPLE: Recovery Internalization through Process-Level Policy Learning for Long-Horizon Agen |
| prop-kn-8832cabca309a495 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：(1) 应通过小组工作对需要立即改进的主要领域取得一致意见 |
| prop-kn-8c4fded2eb33923b | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：请输入验证码下载附件 |
| prop-kn-8fb1fa6a2720218f | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek-V4.1-Flash-1017: Wish-Driven Programming Made Real | DeepSeek API Docs |
| prop-kn-96ae0a076b05ee6f | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：deepseek-harness（deepseek-ai/deepseek-harness） |
| prop-kn-a1a77afbec26afe7 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness｜共探智能上限 |
| prop-kn-ab2ced24c185e4cf | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Beyond Individual Intelligence: Surveying Collaboration, Failure Attribution, and Self |
| prop-kn-ae6256f08c3fdeb2 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Change Log Summarizer |
| prop-kn-b2bfa71e0e54fa40 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：NavGPT-3: Harnessing Context in a Hierarchical Navigation Runtime |
| prop-kn-bb1fa2fda262b654 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek V4-Flash-Vision-Exp 上线 |
| prop-kn-bd128df06c563233 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：NOMOS: Compiling Written Policies into Statically Verified Tool-Call Gates for LLM Agents |
| prop-kn-c00284e7220add45 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布全新Agent架构“Super-agent” |
| prop-kn-c482b4f65d2526a5 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek | 深度求索 |
| prop-kn-cb23c8592d64c9c9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：CANNBot-CAKE: Collaborative Agentic Kernel Evolution for Ascend NPU |
| prop-kn-d32b3d1af731c5a7 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：A Multi-Agent Orchestrated RAG System for Intelligent Information Retrieval |
| prop-kn-d34063784cf4850a | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：绷不住,DeepSeek Super-agent: Router动嘴，Worker干活 |
| prop-kn-d45b8dc5286f80fc | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：AI 智能体从概念走进场景 |
| prop-kn-d4e6a97088f2a37c | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：EMMA: Event-Driven Multimodal Memory System with Multi-Agent Retrieval |
| prop-kn-d676593299ddcd64 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：刚刚，DeepSeek重磅开源：Agent底座架构！ |
| prop-kn-d72eebd3d96950d5 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek-V4.1-Flash-1017 |
| prop-kn-dbe59ebe42d70642 | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：15F.1 委派模式在 Agent 系统中的应用 |
| prop-kn-f1edd1c487a8944b | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek 开源 Super-agent：Agent 不下班、不用你 @，任务完成时间直接砍半 |
| prop-kn-f2bbe476dd03fe70 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：黑鲸出水 DeepSeek Harness开发者预览版上线 |
| prop-kn-f31adb3857a69154 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Knowledge intensive agents |
| prop-kn-f52cf2caf36722ce | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Chronos: Temporal-Aware Conversational Agents with Structured Event Retrieval for Long-Term  |
| prop-kn-f6c21fba67f87acf | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：RoleFlow: Self-Evolving Multi-Role Agentic Collaboration via Structural Adaptation |
| prop-kn-facba8f71607ef6f | pending | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Strictly format your response with above special tokens and follow these constraints |
| prop-kn-fb8000f4edccba93 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Agent Evolution: Capability-Mechanism Co-evolution |
| prop-kn-fbb421b9d9d53fb2 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布创作者模式 |
| prop-kn-fcd20262b0c00860 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：JavaScript is disabled |

## 分析口径

- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：需要受控 A/B 或额外证据；不能把评估结论当事实。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
