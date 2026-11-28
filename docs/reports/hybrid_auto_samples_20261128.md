# auto 策略连续样本（2026-11-28）

同一 App，per-goal 目标：

## 延迟目标（max_latency_ms=5000）

```text
lat1：done，resolved=speed，planner=cloud，elapsed=1356ms，tokens=1017
lat2：done，resolved=speed，planner=cloud，elapsed=1376ms，tokens=1177
```

## token 目标（max_tokens=500）

```text
tok：done，resolved=cheap，planner=local，elapsed=18989ms，tokens=7837（本地）
```

## 结论

```text
延迟目标 2/2 走 cloud，约 1.35–1.38s
token 目标走 local，约 19s，0 cloud token
全部 done，auto 解析稳定
```