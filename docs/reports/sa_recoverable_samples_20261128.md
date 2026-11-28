# 自然可恢复重试样本（2026-11-28）

连续 3 个真实瞬时失败样本：

```text
sample 1：first=pending，second=done，hints=1
sample 2：first=pending，second=done，hints=1
sample 3：first=pending，second=done，hints=1
passed：3 / 3
```

累计指标：

```text
retry_hint_runs：7
retry_hint_done：5
retry_hint_rate：0.7143
```

## 说明

- 失败均来自真实文件系统冲突（同名目录阻塞写入）。
- 每轮解除阻塞后重试成功，objective 不变。
- 第二轮均带补证提示。
- 成功主要来自阻塞解除；提示是否提升选择质量仍需对照实验。

## 复现

`scripts/autonomy_recoverable_samples.py`