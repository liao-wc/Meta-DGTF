# 混合选路预算估算（2026-11-28）

## 新增

```text
estimate(task)：est_tokens / cloud_avg_tokens / est_latency_ms / chars
budget.estimate 写入 hybrid 决策
```

## 规则

```text
max_tokens < 1000 → 排除 cloud
est_tokens > max_tokens → 排除 cloud（token_budget_too_low）
```

## 示例

```text
task=运行命令：echo A
est_tokens=907
cloud_avg_tokens=1021
est_latency_ms=1600
max_tokens=500 → cloud 被排除
```

## 回归

test_budget_estimate PASS；hybrid tests 11 passed