# 真实不可恢复任务的提示重试指标（2026-11-28）

## 目标

```text
修复 tools/does_not_exist_retry.py：把「A」替换为「B」
```

## 逐轮结果

```text
attempt 1：pending，hints=0
attempt 2：pending，hints=1，含“关键层缺失”和“补证据动作”
attempt 3：failed，hints=1，含“关键层缺失”和“补证据动作”
```

## 指标

```text
retry_hint_runs：3
retry_hint_done：1
retry_hint_rate：0.3333
```

done=1 来自上一轮受控恢复实验；本次真实任务两轮带提示均失败，
指标如实反映，没有把失败虚增为成功。

## 结论

```text
提示进入下一轮任务：已验证
不可恢复任务仍失败：已验证
提示重试指标不虚增：已验证
```

## 复现

`scripts/autonomy_hint_failure.py`