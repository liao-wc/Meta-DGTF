# 目标内两步执行样本（2026-11-28）

## 两条真实替换任务

```text
替换样本1：A → B
  status=done，attempts=1，file=B，dnt_ok=true，covered=11
替换样本2：HELLO → WORLD
  status=done，attempts=1，file=WORLD，dnt_ok=true，covered=11
passed：2 / 2
```

## 意义

```text
读→写 由同一目标内部完成
文件内容机器验证正确
DNT 11 层覆盖完整
```

## 复现

`scripts/autonomy_two_step_samples.py`