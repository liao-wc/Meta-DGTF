# SA 自主修复引擎真实源码（2026-11-28）

## 目标

修补 `dgtf_engine/dgtf_v2/agent_repair.py` 中两处 subprocess 文本解码风险。

## SA 动作

通过 action_governor.file_patch：

1. `git apply --check` 捕获补：
   `encoding="utf-8", errors="replace"`
2. `git apply` 捕获补：
   `encoding="utf-8", errors="replace"`

## 验证

- 两处补丁：ok=true，stop_reason=ok
- `python -m py_compile dgtf_engine/dgtf_v2/agent_repair.py`：PASS
- 文件内两处 errors="replace" 已就位

## 意义

SA 已能在真实**引擎源码**上执行：

```text
定位 → file_patch → py_compile 验证
```

不仅是应用层脚本，也包括 dgtf_engine 目录。
