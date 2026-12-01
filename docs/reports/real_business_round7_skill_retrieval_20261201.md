# 新目标第7轮：技能检索效果追踪

## 发现

- 初始 hit_ratio=1.0 是假高：active 状态本身给分，任何任务都会返回技能。

## 实现

- prompt_block 记录每次检索：goal/ids/names/返回数。
- 增加真实 token 相关性：relevant_n / relevant。
- retrieval_stats：hit_ratio + relevant_ratio。
- 学习快照纳入 skill_retrieval_total / relevant_ratio。

## 真实数据

- 10个真实任务 governor 构建：
  total=10，hits=10，hit_ratio=1.0。
  relevant_hits=9，relevant_ratio=0.9。
- 快照：skill_retrieval_total=10，relevant_ratio=0.9。
- pending=0。

## 发布

- App 2.16.278