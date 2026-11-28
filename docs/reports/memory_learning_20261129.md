# SA 自反馈学习记忆状态（2026-11-29）

## 总量

```text
memory 记录：1380
  done：754
  failed：626
教训索引可见：200 条（索引上限 2000）
memory_hit_rate：80.94%
retry_hint：72 次，其中成功 17（23.61%）
hybrid：692 次，成功 606（87.57%）
```

## 执行臂（planner arms）

```text
deterministic：421 次 / 362 done / 0 token / avg 6910ms
mcp：219 次 / 210 done / 0 token / avg 1504ms
local：6 次 / 6 done / 26615 token / avg 33745ms
cloud：7 次 / 7 done / 6504 token / avg 1690ms
```

## 混合模式（hybrid modes）

```text
engine_first：305 / 291 / avg 9103ms
deterministic_first：128 / 99 / avg 2481ms
mcp_first：216 / 206 / avg 1595ms
local_first：8 / 8 / avg 15140ms
evidence_first：35 / 2 / avg 196ms（小样本，需继续观察）
```

## 真实任务 vs 空转动作

```text
全部：1380 / 754 done / 54.64%
真实任务（排除重试提示）：1357 / 752 / 55.42%
重试提示：23 / 2 / 8.70%
空转动作（无证据且仅≤1层）：499 / 0 / 0%
有效任务（排除重试提示和空转动作）：879 / 752 / 85.55%
```

说明：空转动作里包含刻意构造的失败目标（如套件的失败回滚用例），
所以有效任务成功率只用于工程观察，不等同于“所有目标都该成功”。

## 解读

```text
- MCP 臂当前成功率高、0 token、约 1.5s，是本地任务的最优路径。
- deterministic 臂量大但平均 6.9s，说明不少任务仍走较长规划链。
- local/cloud 样本少，不用于结论。
- evidence_first 样本小且成功低，保留为待修复/待观察项，不粉饰。

## evidence_first 调查

```text
抽样 35 次 evidence_first：
- 多数目标标题是“验证证据先行重试”这类重试提示，
  没有可执行的具体动作（无 shell/file/MCP 调用）。
- 动作治理层 tool_events=0，返回 plan_rejected/exec_failed，
  DNT 判 substantive=false，缺 L5/L7/L9 证据。
- 这不是混合策略塌陷，而是 DNT 正确拒绝了“空转重试”。

结论：不把这类失败计入“策略有效”分母；
后续可把重试提示与真实任务分开统计。
```
```

## 产物

```text
docs/reports/memory_learning_20261129.json
scripts/memory_learning_report.py
```