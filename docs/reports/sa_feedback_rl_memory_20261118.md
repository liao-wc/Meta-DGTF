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
