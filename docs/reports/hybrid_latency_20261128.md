# 混合臂延迟/成本统计（2026-11-28）

## 新增

```text
action_governor result.meta.hybrid_elapsed_ms
memory engine.hybrid_elapsed_ms
hybrid_modes.{mode}.total_ms
hybrid_modes.{mode}.avg_ms
```

## 真实读数

```text
deterministic_first：runs 13，done 4，total_ms 830，avg_ms 63.8
engine_first：runs 10，done 8，total_ms 0（历史记录无耗时字段）
evidence_first：runs 2，done 0，total_ms 0
```

## 说明

deterministic 臂平均约 64ms；历史 engine_first 没有耗时字段所以为 0，
后续新目标会自动累积真实延迟。