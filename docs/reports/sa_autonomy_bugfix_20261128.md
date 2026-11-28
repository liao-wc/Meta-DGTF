# SA 自主代码修复真实 Bug（2026-11-28）

## 发现

扫描 subprocess 文本捕获，发现 19 处 `text=True` 缺少 encoding/errors。

## SA 动作层修复

通过 action_governor 的 `file_patch`：

```text
修复 dgtf_super_agent/src/watchdog.py：
把「capture_output=True, text=True, timeout=15)」
替换为「capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace")」
```

结果：

- ok：true
- stop_reason：ok
- 替换 1 处
- `python -m py_compile dgtf_super_agent/src/watchdog.py`：PASS

## 意义

SA 已能在真实项目源码上：

1. 识别一个真实的 Windows 解码风险；
2. 生成精确 old/new 补丁；
3. 执行替换；
4. 编译验证；
5. 留下 file_patch 证据。

不是生成新文件，而是修改真实源码。
