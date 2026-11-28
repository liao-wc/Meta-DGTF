# 滑窗长度调优（2026-11-28）

## 配置

```text
MemoryStore.stats(window=0)
环境变量 DGTF_STATS_WINDOW（默认100，范围1–1000）
输出 recent_window
```

## 窗口20实测

```text
DGTF_STATS_WINDOW=20
recent_window=20
recent_planner_arms.deterministic：runs 20，done 16，avg_ms 3450.9
```

## 回归

memory window length configurable  PASS；resilience 66/0