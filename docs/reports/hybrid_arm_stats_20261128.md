# 混合臂运行统计（2026-11-28）

## 指标

新增 memory stats：

```text
hybrid_runs
hybrid_done
hybrid_rate
hybrid_modes：按 mode 的 runs/done
```

## 已观测

```text
hybrid_runs：1
hybrid_done：1
hybrid_rate：1.0
hybrid_modes：engine_first {runs:1, done:1}
```

## 说明

loop 记录 engine.hybrid_mode / first_arm / arms；
后续动作会累积 deterministic_first / evidence_first 等臂的真实成功率。