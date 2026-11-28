# SA 统一状态快照（2026-11-28）

## Goals

```text
done：152
failed：162
active：0
pending：0
total：314
```

## Memory

```text
total：500
done：279，failed：221
hybrid_runs：185，hybrid_rate：0.8486
retry_hint_runs：45，rate：0.3333
memory_hit_runs：320，rate：0.6937
```

## Hybrid modes

```text
engine_first：runs 138，done 132，avg 9803ms
deterministic_first：runs 38，done 25，avg 1486ms
evidence_first：runs 9，done 0，avg 82ms
```

## Planner arms

```text
deterministic：runs 133，done 123，avg 8136ms
local：runs 6，done 6，avg 33745ms，avg_tokens 4436
cloud：runs 7，done 7，avg 1690ms，avg_tokens 929
```

## 首臂

```text
engine：runs 147，done 132，avg 9208ms
deterministic：runs 38，done 25，avg 1486ms
```

## 完整性与健康

```text
audit：ok=true，rows=2099，broken=[]
engine runtime coverage：11/11
App：2.16.142，commit c97367e9
health warnings：[]
```

## 观察

- evidence_first 全部来自失败重试，done=0，如实记录。
- cloud 臂 7/7 成功，平均 929 tokens / 1.69s。
- local 臂 6/6 成功，但平均 33.7s，成本/延迟明显更高。
- deterministic 平均延迟被历史长任务拉高，后续可用滑窗统计。

快照：`docs/reports/sa_state_snapshot_20261128.json`
## 滑窗统计（2026-11-28）

```text
recent_planner_arms（最近100条）：
  local：runs 3，done 3，avg_tokens 6594.3，avg_ms 24058.3
  deterministic：见快照 JSON
```

预算估算已改用 recent_planner_arms：

```text
cloud_avg_tokens 从 lifetime 510 变为 recent 1097
est_latency_ms 从 1618 变为 1719
```

说明历史长任务不再污染当前成本决策。
