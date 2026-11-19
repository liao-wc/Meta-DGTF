# SA 自反馈强化学习 + 记忆层（2026-11-18）

结合 DeepSeek 官方技术路线，落到 SA 的编排层，不训练模型权重。

## 对应官方技术

- DeepSeek-R1：纯 RL、self-verification / reflection、规则化奖励
- DeepSeekMath：GRPO，组内相对优势，不需要 value model
- DeepSeek-V4：100 万上下文、CSA/HCA、KV 压缩
- DeepSeek-V4.1-Flash：CED、CSA2 + FP4 KV、890 bytes/token
- DeepSeek API 上下文硬盘缓存：稳定前缀、cache hit/miss token
- DSec：隔离 rollout、防 reward hacking

## 实现

### 1. 记忆层

模块：dgtf_super_agent/src/dgtf_arch/feedback_memory.py

双层存储：

- dgtf_memory/sa_feedback/episodes.jsonl
  - 每次 run 的 task / task_class / capability / mode / backend / ok /
    quality / reward / ms / summary / run_id
- dgtf_memory/sa_feedback/q_table.json
  - state = task_class | capability
  - action = answer / fast_tool / native
  - q / visits / group_mean / group_std / last_adv

另加语义记忆：

- semantic.json：按 task_class + mode 聚合 success_rate / avg_reward / avg_ms
- 每 10 条 episode 自动 consolidate 一次

召回：

- recall(task, k)：字符 bigram + 词法 Jaccard 相似度
- memory_block(task)：稳定标题 + 语义模式 + top-k 情节，最多 1600 字
- 明确标注“只作参考，不是事实来源；不臆造未发生的证据”

### 2. 自反馈 RL

GRPO 式组内相对更新，不需要 value model：

1. 同一 state 的近期 raw reward 保留最多 32 个
2. 计算组内 mean / std
3. advantage = (reward - mean) / (std + eps)
4. target = 0.5 + 0.5 * tanh(clip(advantage))
5. Q ← Q + alpha * (target - Q)
6. 样本门槛 visits >= 3，Q >= 0.2 才允许推荐

奖励来源（确定性，不采信模型自评）：

- run status pass/warn/degraded
- native quality score
- L7 audit
- L8 publication
- L9 acceptance
- 延迟
- 预留成本/人工反馈扩展位

### 3. 接入默认大脑

- pipeline._finish 记录每个真实 run 的 arch → FeedbackMemory.record_arch
- sa_core answer 的 system prompt 追加 memory_block
- sa_core native ctx 增加 memory_recall / memory_hints
- DynamicOrchestrator.optimize 读取 FeedbackMemory.recommend：
  - action/ research 不允许降为 answer
  - visits >= 3、Q >= 0.2
  - 命中则 mode/layers 覆盖，source += feedback_rl
  - action 字段记录推荐来源，便于审计

## 验证

- test_feedback_memory 4/4 PASS
  - episode 记录/召回/Q 更新
  - GRPO 组内 advantage
  - 语义聚合 + memory block
  - DynamicOrchestrator 消费 RL 推荐
- 全量 SA 单测：见本轮最终数字
- fast_gate：见本轮最终数字

## 边界

- 不做模型权重训练；只学习编排动作
- 召回是词法相似度，不是向量检索；后续可接 embedding
- Q 表按 task_class|capability 分桶，跨任务泛化有限
- 当前 reward 不含真实用户满意度；可接 human feedback
- 记忆块只作参考，不能替代证据/审计


## 追加：EML 不是被替代，而是被桥接

原有 EML（dgtf_v2_port/memory.py）是三平面里的知识面：
- 双时态 + 事件溯源；
- episodic / semantic / procedural；
- BM25 + 时近 + tier 的 RRF；
- MMR 去冗余；
- defeated/undecided 保留；
- 只提供调度先验/证据，不直接给答案。

本次新增桥接：
- FeedbackMemory.record_arch 同时向 dgtf_memory/native/memory.jsonl 追加：
  - episodic run_outcome（run_id/task_class/mode/backend/quality/reward/summary）
  - semantic pattern（sa:pattern:<task_class>|<mode>）
- FeedbackMemory.eml_priors(task) 从 EML 召回先验；
- memory_block 同时包含：
  - EML 先验
  - 情节记忆
  - 语义模式
  - 固定标题与“只作参考，不是事实来源”边界
- native 运行时本身继续 EML recall/consolidate；feedback 事件成为其可检索先验。

分工：
- EML = 知识/状态记忆，负责可追溯先验与证据；
- FeedbackMemory = 编排经验/Q 表，负责动作选择；
- 两者共享 memory.jsonl，但不互相冒充答案。


## 追加：人工反馈、失败教训、压缩与 EML 桥

- add_human_feedback(rating, note, run_id)：
  - rating ∈ [-1,1]
  - 写入 human_feedback.jsonl
  - 采用 0.5+0.5*rating 作为 Q 更新 reward
  - 人工反馈不覆盖原始 episode，另写一条 source=human_feedback
- reward 增加 external signoff（pass/partial/fail）
- 失败 run 生成 lesson：stop_reason + audit fail ids + acceptance fail
- memory_block 展示失败教训，并清洗控制字符/长度
- compact()：
  - episodes 截断到上限
  - Q 表只保留 visits>=2
  - 重新 consolidate semantic
  - EML 事件不在此删除
- EML bridge：run_outcome + semantic pattern 写 native memory.jsonl；
  eml_priors 读回并进入 memory_block

CLI：scripts/sa_feedback.py
  --stats / --recall / --rate / --run-id / --note / --compact


## 追加：backend 维度经验
- backend_scores(task_class)：按 backend 聚合 n / success_rate / avg_reward / avg_quality。
- prefer_backend(task, cap, exclude=())：样本 >=2 时推荐最优后端；质量升级时排除 remote。
- sa_core 的可选后端兜底把 prefer_backend 写入 ctx.prefer_backend，
  由 backend_dispatch 排序时优先（不可用仍自动降级）。
- memory_block 增加“后端经验”行；meta.feedback_backend 可审计。
- CLI: scripts/sa_feedback.py --backends
