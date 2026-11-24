# DSH 提案逐条自审与复评报告

时间：2026-11-22T12:43:14+0800
范围：全部 pending 提案

## 汇总

- 审查对象：80（{"pending": 6, "closed": 73, "human_confirmation_required": 1}）
- 自动修复候选：0
- 需人工确认：6
- verdict：{"human_review": 6, "keep_observe": 66, "needs_controlled_eval": 8}
- risk：{"medium": 14, "low": 66}

## 高风险 / 需人工确认清单

| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |
|---|---|---|---|---|
| prop-audit-026c5489a4 | medium | human_review | 重复题目需人工确认：17 组 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-08bec79a8c | medium | human_review | 产物库质量问题需人工确认：needs_evidence=5，unverified=164，answer_ready_false=178，missing_qual | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-b76c48149b | medium | human_review | 异常 run 需人工确认：error=24，interrupted=43 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-audit-ecf787090a | medium | human_review | 产物配对缺口需人工确认：md 无 packed=1237，packed 无 md=39 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-kn-1791d1e464187552 | medium | needs_controlled_eval | 技术知识待复评：Model-Adaptive Assessment for Cost-Efficient Multi-Agent RAG | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-19de22a206dff88e | medium | needs_controlled_eval | 技术知识待复评：DeepSeek开源DeepInfer推理框架，支撑其生产级服务 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-6388904186a31fbf | medium | needs_controlled_eval | 技术知识待复评：DeepSeek，重大发布！ | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-7f311ef921e1df28 | medium | needs_controlled_eval | 技术知识待复评：PEARL: Performance-Efficient Agentic Retrieval-Augmented Generation Thro | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-8fb1fa6a2720218f | medium | needs_controlled_eval | 技术知识待复评：DeepSeek-V4.1-Flash-1017: Wish-Driven Programming Made Real | DeepSeek A | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-c482b4f65d2526a5 | medium | needs_controlled_eval | 技术知识待复评：DeepSeek | 深度求索 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-d72eebd3d96950d5 | medium | needs_controlled_eval | 技术知识待复评：DeepSeek-V4.1-Flash-1017 | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-kn-dfe6067730fa6212 | medium | needs_controlled_eval | 技术知识待复评：DeepSeek算力承压，将开启付费服务？ | 评估项需要受控 A/B、样本量或外部数据；当前证据不足，直接改代码会把评估结论当成事实 / 先设计离线/受控 A/B，记录成本、质量与失败边界 |
| prop-manual-11d70273ff | medium | human_review | 配置GITHUB_TOKEN与FEISHU_WEBHOOK_URL并联调外部通道 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |
| prop-manual-19205b4f57 | medium | human_review | 真跑预算硬停：答案正文被 __BUDGET_STOP__ 占位，需为答案阶段预留预算并过滤哨兵 | 类别/优先级/方案未达到自动修复门槛 / 人工确认后再执行 |

## 全部 pending 逐条结果

| ID | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |
|---|---|---|---|---|---|---|
| prop-audit-026c5489a4 | pending | general | - | medium | human_review | 否 | 重复题目需人工确认：17 组 |
| prop-audit-08bec79a8c | pending | general | - | medium | human_review | 否 | 产物库质量问题需人工确认：needs_evidence=5，unverified=164，answer_ready_false=178，missing_quality=0 |
| prop-audit-b76c48149b | pending | general | - | medium | human_review | 否 | 异常 run 需人工确认：error=24，interrupted=43 |
| prop-audit-ecf787090a | pending | general | - | medium | human_review | 否 | 产物配对缺口需人工确认：md 无 packed=1237，packed 无 md=39 |
| prop-kn-0202fe4c3f3dd620 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Behind EvoMap: Characterizing a Self-Evolving Agent-to-Agent Collaboration Network | S |
| prop-kn-039f1f3bc31ee3b7 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：伟大的我 · 更新记录 |
| prop-kn-0495158c569ff08d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek开源Agent架构，想让人少给AI打工 |
| prop-kn-050535d8a5bcc067 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：GitHub - holny/Agent-Harness-Develop-Book: Agent Harness (Loop Engineering) dev guide — comp |
| prop-kn-072423607009d518 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek从入门到精通：这份资料对AI新人到底值不值得看（附源文件） |
| prop-kn-0defd489ecbadb84 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Evolve as a Team: Collaborative Self-Evolution for LLM-based Multi-Agent Systems | Sem |
| prop-kn-107fc5a156497b08 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：@gm-hz/dsh-dag-workflow - ⚠️ |
| prop-kn-118fa57825571856 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：UniGuard: Multi-View Guardrail Learning for Cross-Interface Safety Generalization |
| prop-kn-1563db8c4702c4a9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Harness²: Propose-Probe-Compose for Recursive Agent Harness |
| prop-kn-1791d1e464187552 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：Model-Adaptive Assessment for Cost-Efficient Multi-Agent RAG |
| prop-kn-17defb0b6f277553 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness官宣建设插件市场-AET-电子技术应用 |
| prop-kn-19de22a206dff88e | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek开源DeepInfer推理框架，支撑其生产级服务 |
| prop-kn-1e4b2dcd1a358401 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness 设计解析：从 Agent Harness 的六个关键决策讲起 |
| prop-kn-25cfcb9e48c16c84 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：scientific-eval-environments/zh/works/co-evolution-agentic-systems-survey.md at main · yuema |
| prop-kn-3161b465d3cd9c31 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Training the Whole Agent, Not Just the Model |
| prop-kn-34bfc22e98205323 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：由于几何平均收益率能更好地反映股市收益率的长期趋势，故采用2011年至2020年共十年的几何平均收益率的均值 \(10.34\%\) 与同期剩余年限超过10的国债到期收益率平均值 \( |
| prop-kn-38d510e2735cd465 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness 宣布推出 Creator Mode：把想法变成能用的插件，七个演示提示词同步公开 |
| prop-kn-3b989c995a0cebcf | closed | agent_daemon_knowledge | already_applied | low | keep_observe | 否 | 技术知识待复评：The Context-Aware Data Fabric (CADF): Dynamic Context Pruning for Cost-Optimized Agentic AI  |
| prop-kn-3e215bcf6ebdec31 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Super-agent：从单 Session 到持续运行的 Agent 系统 |
| prop-kn-40a9137e98fabc44 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：WebWorld: Browser as a World Model for Web Code Self-Improvement |
| prop-kn-40d834ab47676d14 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：F-PoT: Algorithm-Hardware Co-Design for Ultra-Low-Bit Power-of-Two Transformer Quantization  |
| prop-kn-42d4939d9f775605 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：en |
| prop-kn-44a05a3eae98c684 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：南京农业大学博硕士学位论文管理系统 |
| prop-kn-452d72c0428d12c9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：预测题误判事实题的修复 |
| prop-kn-4909846a4d7535a4 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：VISTA: Verified Belief-Centric LLM Agents for Safe Network Management |
| prop-kn-4c9122722cb8f050 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：dsh-plugin-tlnotify - 这一条也是修出来的（三轮）：① 原来多选和单选走同一条路，第一次点击就把整题答了，点第二个 |
| prop-kn-51a3cf80cc4e2259 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：HiVA: Self-organized Hierarchical Variable Agent via Goal-driven Semantic-Topological Evolut |
| prop-kn-558c26612cff115f | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：<table><tr><td>·如果有需要，可以重新安排预约吗 |
| prop-kn-5d46e1a2c391734d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布创作者模式，下一代大模型计划基于华为昇腾芯片预训练 |
| prop-kn-5fdd0a5cd62b94f3 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Table 7 from Evolve as a Team: Collaborative Self-Evolution for LLM-based Multi-Agent System |
| prop-kn-6388904186a31fbf | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek，重大发布！ |
| prop-kn-64057da837013fc8 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：根据您选择的证件类型，请您做好拍照准备 |
| prop-kn-66080eeb11e5ad74 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：SCOPE: Compiling Natural-Language Policies into Neurosymbolic Predicate Programs |
| prop-kn-67c134b0f6d09501 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：What Coding Agents Leave Unsaid: Measuring Task-State Gaps Between Execution and Reports |
| prop-kn-6b55cc2224e4178e | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：deepseek-harness/.agents/notes/implemented/architecture/2026-06-21-bounded-llm-request-recov |
| prop-kn-6b7853eb8320f3cc | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Release v0.2.1-rc.1 · deepseek-ai/deepseek-harness |
| prop-kn-6f9b7426c959757b | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Figure 8 from SAGE: Multi-Agent Self-Evolution for LLM Reasoning | Semantic Scholar - SAGE:  |
| prop-kn-72143dcb4117d444 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：收款人确认（Confirmation of Payee - CoP）常见问题解答 |
| prop-kn-75b78bf87aa636ef | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：A Survey of Self-Evolving Agents: On Path to Artificial Super Intelligence |
| prop-kn-7f311ef921e1df28 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：PEARL: Performance-Efficient Agentic Retrieval-Augmented Generation Through Learned Orchestr |
| prop-kn-87e5979dd1511f26 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：技术知识待复评 |
| prop-kn-8831bf2a81bcc48d | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：RIPPLE: Recovery Internalization through Process-Level Policy Learning for Long-Horizon Agen |
| prop-kn-8fb1fa6a2720218f | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek-V4.1-Flash-1017: Wish-Driven Programming Made Real | DeepSeek API Docs |
| prop-kn-9497e297f89e4b6e | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：dsh-msg-nav-track：DeepSeek Harness 插件导读 |
| prop-kn-950abde35df846bf | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Task 02: Add explicit latest-message navigation |
| prop-kn-96ae0a076b05ee6f | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：deepseek-harness（deepseek-ai/deepseek-harness） |
| prop-kn-a1a77afbec26afe7 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek Harness｜共探智能上限 |
| prop-kn-ab2ced24c185e4cf | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：[PDF] Beyond Individual Intelligence: Surveying Collaboration, Failure Attribution, and Self |
| prop-kn-b2bfa71e0e54fa40 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：NavGPT-3: Harnessing Context in a Hierarchical Navigation Runtime |
| prop-kn-bb1fa2fda262b654 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek V4-Flash-Vision-Exp 上线 |
| prop-kn-bd128df06c563233 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：NOMOS: Compiling Written Policies into Statically Verified Tool-Call Gates for LLM Agents |
| prop-kn-bfebed0954c4324e | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：及时掌握进展 |
| prop-kn-c00284e7220add45 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布全新Agent架构“Super-agent” |
| prop-kn-c482b4f65d2526a5 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek | 深度求索 |
| prop-kn-cb23c8592d64c9c9 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：CANNBot-CAKE: Collaborative Agentic Kernel Evolution for Ascend NPU |
| prop-kn-d32b3d1af731c5a7 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：A Multi-Agent Orchestrated RAG System for Intelligent Information Retrieval |
| prop-kn-d34063784cf4850a | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：绷不住,DeepSeek Super-agent: Router动嘴，Worker干活 |
| prop-kn-d45b8dc5286f80fc | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：AI 智能体从概念走进场景 |
| prop-kn-d4e6a97088f2a37c | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：EMMA: Event-Driven Multimodal Memory System with Multi-Agent Retrieval |
| prop-kn-d72eebd3d96950d5 | closed | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek-V4.1-Flash-1017 |
| prop-kn-dc045d14d9198a91 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek开始限制使用 |
| prop-kn-dfe6067730fa6212 | pending | agent_daemon_knowledge | evaluate | medium | needs_controlled_eval | 否 | 技术知识待复评：DeepSeek算力承压，将开启付费服务？ |
| prop-kn-e7ec3bac8187f82f | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：高校注意！DeepSeek工具能力按次计价 |
| prop-kn-f02c271d030ddef1 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布“英雄帖”，所有部门规模至少扩大一倍 |
| prop-kn-f1d6cfa652a59df1 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：央行这份报告里，关于投资的信号该怎么读？ |
| prop-kn-f2bbe476dd03fe70 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：黑鲸出水 DeepSeek Harness开发者预览版上线 |
| prop-kn-f31adb3857a69154 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Knowledge intensive agents |
| prop-kn-f5223872b7ceada4 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：【2027年备考】环境影响评价师-案例分析重点知识点总结_环球青藤快问 |
| prop-kn-f52cf2caf36722ce | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Chronos: Temporal-Aware Conversational Agents with Structured Event Retrieval for Long-Term  |
| prop-kn-f6c21fba67f87acf | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：RoleFlow: Self-Evolving Multi-Role Agentic Collaboration via Structural Adaptation |
| prop-kn-fb8000f4edccba93 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：Agent Evolution: Capability-Mechanism Co-evolution |
| prop-kn-fbb421b9d9d53fb2 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：DeepSeek发布创作者模式 |
| prop-kn-fcbe42e6c283e6a6 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：《不束高阁》〈《高性价比人生指南》:“纯过日子人”的高明操作！｜84〉- Apple Podcast |
| prop-kn-fcd20262b0c00860 | closed | agent_daemon_knowledge | observe | low | keep_observe | 否 | 技术知识待复评：JavaScript is disabled |
| prop-manual-11d70273ff | human_confirmation_required | general | - | medium | human_review | 否 | 配置GITHUB_TOKEN与FEISHU_WEBHOOK_URL并联调外部通道 |
| prop-manual-19205b4f57 | pending | general | - | medium | human_review | 否 | 真跑预算硬停：答案正文被 __BUDGET_STOP__ 占位，需为答案阶段预留预算并过滤哨兵 |

## 分析口径

- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。
- knowledge evaluate：需要受控 A/B 或额外证据；不能把评估结论当事实。
- knowledge observe：保持观察，达到触发条件再评估。
- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。
- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。
