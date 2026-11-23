# fullchain __BUDGET_STOP__ 诊断 2026-11-24

## 现象
- 200k max_tokens 真实任务仍以 __BUDGET_STOP__ 闭合。
- fullchain 结构 10/10 PASS，fidelity 1.0。
- answer_quality=unverified。

## 关键读数
- raw_max_tokens=200000
- effective_stop=170000
- ops_stop=140000
- answer_reserve=30000
- used_tokens=168426
- hard_hit=false
- ops_stop_hit=true
- stop_reason=ops_budget_reserved
- stop_stage=anchor_crosscheck

## 结论
不是 max_tokens 不足，而是：
- ops/eval 阶段用掉了 140k 预留线。
- 停止点 anchor_crosscheck 已用 168426，接近 effective 170000。
- 答案段 30k 预留未真正进入 all decision。

## 下一步
- 提高 ops 预算或降低 anchor_crosscheck 成本。
- 单纯继续加大 max_tokens 只会扩大 ops 花费，不保证 all decision。
