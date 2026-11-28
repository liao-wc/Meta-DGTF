# SA 自主修复剩余解码风险（2026-11-28）

## 背景

扫描发现 19 处 subprocess 文本捕获缺 encoding/errors。

## SA 动作层修复

通过 action_governor.file_patch 连续修复 `scripts/acceptance_stall_guard.py` 三处：

1. tasklist 捕获（timeout=10）
2. PowerShell 进程快照（timeout=30）
3. Get-Process CPU 快照（timeout=30）

统一补：

```python
encoding="utf-8", errors="replace"
```

## 验证

- 三处补丁均 ok=true，stop_reason=ok
- `python -m py_compile scripts/acceptance_stall_guard.py`：PASS
- 文件内 errors="replace" 现在覆盖 3 处 subprocess 捕获

## 累计

- watchdog.py：1 处
- acceptance_stall_guard.py：3 处
- 共 4 处真实解码风险已修

## 意义

SA 已能对真实源码做“扫描 → 精确补丁 → 编译验证”的重复闭环。
