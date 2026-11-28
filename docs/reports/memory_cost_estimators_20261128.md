# 成本估计策略对比（2026-11-28）

## 数据

```text
memory.jsonl 最近记录
对比：lifetime / window100 / window20 / decay0.9
```

## deterministic avg_ms

```text
lifetime：8032.4（n=140）
window100：6250.1（n=93）
window20：3755.8（n=20）
decay0.9：5041.2（权重10.0）
```

## cloud avg_ms / avg_tokens

```text
lifetime：1690.4ms / 929.1 tokens（n=7）
window100：1719.2ms / 1096.6 tokens（n=5）
window20：无样本（最近20条全是 deterministic）
decay0.9：1591.4ms / 1099.1 tokens（权重0.00064）
```

## local avg_ms / avg_tokens

```text
lifetime：33745.0ms / 4435.8 tokens（n=6）
window100：26220.0ms / 7221.0 tokens（n=2）
window20：无样本
decay0.9：20710.1ms / 7690.4 tokens（权重0.00031）
```

## 结论

```text
window20 太短：cloud/local 最近无样本，预算会丢失局部/云端成本
decay0.9 保留历史样本但给近期更高权重，结果更平滑
当前 window100 对 deterministic/cloud 合理，但 local 样本少
```

建议：生产预算用 window100 + decay0.9 的加权平均值；
在样本不足时回退 lifetime。