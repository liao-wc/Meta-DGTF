# 0 分类细化（2026-11-04）

> 原先把“答案为空”记为 unclassified_zero；现在细分：

- no_answer：答案为空/无答案；
- off_target：未针对本题/跑题；
- evidence_gap：证据不足；
- honest_unknown：不可判定/留白；
- process_cut：体力/截断；
- unclassified：仍无法分类；

## 真实样本
- dialectic 真实 pack 的 reason=“答案未针对本题（答案为空）”；
- 现在分类为 no_answer，而不是 unclassified_zero；
- 只影响读数，不改变 answer_ready。
