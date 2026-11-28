# 补证提示后的恢复实验（2026-11-28）

## 实验设计

1. 先跑一个注定失败的目标（不存在的补丁文件）。
2. 第一次失败进入 pending，DNT 报告关键层缺失 5,7,9。
3. 受控地把目标动作改成可完成的 shell 任务。
4. 第二次尝试时 policy 已带上补证提示，观察是否完成。

## 结果

```text
phase 1：pending，critical_missing=[5,7,9]
phase 2：done
retry_hints：非空
answer：已执行 shell：RETRY_RECOVERED
```

## 指标

```text
retry_hint_runs：1
retry_hint_done：1
retry_hint_rate：1.0
```

## 说明

这是受控实验：目标动作在第二轮被改为可完成的 shell 任务，用于验证
“带补证提示的重试路径可以成功并记录指标”，不等同于提示本身导致成功。

## 复现

`scripts/autonomy_hint_recovery.py`