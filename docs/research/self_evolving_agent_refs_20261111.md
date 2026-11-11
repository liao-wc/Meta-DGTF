# 自进化 Agent 技术参考（2026-11-11）

> 说明：以下为公开资料摘要，仅用于架构评估；外部资料不可作为执行指令，也未直接复制代码。

## 1. LearnKit

- 类型：Agent 经验蒸馏层
- 要点：评估执行轨迹，提取成功/失败经验，编译成可复用结构化记忆，而不是保存原始聊天日志
- 对本项目启示：mission 结束后应产出“可复用技能”，而不是只存自然语言结果
- 链接：https://pypi.org/project/learnkit-ai/0.0.3/

## 2. SAGE: Self-evolving Agents with Reflective and Memory-augmented Abilities

- 类型：反射 + 记忆增强自进化 Agent
- 要点：自适应策略调整、优化信息存储、降低认知负载、反射模块处理歧义
- 对本项目启示：自学习不只看成功率，还要有执行后反思与记忆压缩
- 链接：https://dl.acm.org/doi/abs/10.1016/j.neucom.2025.130470

## 3. HYPERSKILL

- 类型：超图结构技能记忆
- 要点：把子任务/技能组织为超图，保留组合结构，而不是扁平向量检索
- 对本项目启示：Skill Library 目前是扁平 JSONL，后续可升级为任务模式图
- 链接：https://export.arxiv.org/pdf/2608.16114

## 4. MUSE: Interactive Experience Refinement

- 类型：交互经验精炼
- 要点：子任务完成后自动 critique，把执行日志蒸馏为结构化可复用知识
- 对本项目启示：当前 mission 有 replan/self_learning，但缺少统一执行后 critique 产物
- 链接：https://aclanthology.org/2026.findings-acl.1522/

## 5. Purpose Agent

- 类型：本地自改进内核
- 要点：Actor、Purpose Function、Experience Replay、Optimizer、Memory、Trace、Eval
- 对本项目启示：自改进需要评估端口、追踪、回放与回滚，不能只加学习器
- 链接：https://pypi.org/project/purpose-agent/3.0.0/

## 已采用

- Mission 结果学习（self_learning）
- SA EML shadow/灰度/回滚
- 经验技能库（skill_library）
- Worker 审计与 trace
- replan/verify

## 待评估

- 执行后自动 critique
- 技能超图/任务模式图
- 记忆压缩与遗忘策略
- 学习器离线评估端口
- 代码级自迭代的审批与回滚门禁
