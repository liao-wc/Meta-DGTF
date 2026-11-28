# 真实可恢复重试（2026-11-28）

## 场景

目标：`运行命令：python tmp/recover_writer.py`

第一次执行前，目标路径被同名目录阻塞；
第一轮失败后解除阻塞（不改 objective），第二轮重试成功。

## 结果

```text
phase 1：pending，attempts=1，last_error=exec_failed，critical_missing=[9]
phase 2：done，attempts=2，retry_hints=1
answer：已执行 shell：RECOVER_WRITE_OK
```

## 指标

```text
retry_hint_runs：4
retry_hint_done：2
retry_hint_rate：0.5
```

## 说明

- 失败是真实文件系统冲突，不是伪造。
- 第二轮的补证提示被带入 planner。
- 成功来自阻塞解除；提示是否加速选择，需要更多自然样本评估。

## 复现

`scripts/autonomy_recoverable_retry.py`