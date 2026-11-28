# 失败→关键层缺失→补证提示 端到端（2026-11-28）

## 目标

```text
修复 tools/does_not_exist_hint.py：把「A」替换为「B」
```

## 第 1 轮

```text
status：pending
retry_hints：[]
failing layer：exec_failed
```

## 第 2 轮

```text
retry_hints：
上轮失败层：1，错误：exec_failed
运行时关键层缺失：5,7,9
补证据动作：L5 工具执行证据 …
            L7 审计证据行 …
            L9 verifier passed …
```

## 修复点

- DNT 把缺失层放在 `layer_runtime.critical_missing`。
- policy 原先只读 `critical_missing_layers`，真实循环拿不到。
- 现在两处都读，并映射为具体补证据动作。

## 结论

```text
失败 → 归因 → 关键层缺失 → 下一轮任务带补证动作
```

## 复现

`scripts/autonomy_retry_hints.py`