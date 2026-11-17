# DGTF 1:1 原生架构 · Round 13 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. 质量“双盲/模型评审”实验

新增 scripts/native_quality_judge.py：

- 取 Round 9 的两个 answer_ready 样本，生产/原生答案匿名成 A/B；
- 每个样本调用 2 次（AB/BA 交换顺序），检测位置偏差；
- 评审模型 deepseek-chat，四维 1-5 分 + winner。

结果：

| 样本 | AB 顺序 | BA 顺序 | 结论 |
|---|---|---|---|
| 创造与秩序 | 生产胜 | tie | 不稳定 |
| 默认是否不可外包 | 原生胜 | 生产胜 | 随位置翻转 |

关键发现：**非 tie 情况下评审几乎总选 A**，存在强位置偏差；因此模型评审不能替代人工/双盲质量标签。
证据：docs/reports/native_quality_judge_r13.json

## 2. native_retrieval 默认策略

- native_retrieval 不显式给值时：
  - DGTF_SA_NATIVE_RETRIEVAL=auto（默认）且 ctx.allow_web=true 且非 no_web → 自动检索；
  - 否则不检索，避免无 key/网络环境阻塞；
- 显式 native_retrieval=true/false 优先；App 已透传。
- 检索结果仍只作层 prompt 参考，不直接当答案。

## 3. 性能基线（后续调优用）

新增 scripts/perf_baseline_r13.py，聚合现有证据：

| 指标 | 数值 |
|---|---|
| native 运行中位耗时（5 次） | 31.7s |
| native 答案中位长度 | 1088 字 |
| native 中位费用 | ¥0.037 |
| 生产包中位 wall（不同任务） | 174.4s |
| 生产包中位费用 | ¥0.114 |
| App 本地 chat p95 | 34.05ms |
| App dry p95 | 348.37ms |
| cold import | 145.34ms |

⚠ 生产包与 native 任务不同，不能直接当同任务加速比；这是后续舰队化调优的基线。
证据：docs/reports/perf_baseline_r13.json

## 4. 验证

- native 单测 19/19 PASS
- native 门禁 17/17 PASS
- SA 全量单测 267/267 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 人工/双盲质量 | 模型评审暴露位置偏差，不能替代人工 |
| 默认接管 | native_policy 默认 off |
| 生产样例口径 | answer_ready/closure 不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能调优 | 只有基线，尚未优化 |

目标未完成，goal 继续 active。下一轮：人工/双盲标签协议 + native 默认接管小流量 + 性能优化第一批。
