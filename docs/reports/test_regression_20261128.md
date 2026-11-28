# 真实测试集回归与修复（2026-11-28 · 最新）

## 结果

```text
774 passed, 1 skipped, 32 subtests passed
```

## 最近修复

- 混合窗口/decay 成本统计。
- 审计链跨进程锁 + repair + 并发验证。
- 后台 tick 异常不再静默：写入 bg_errors.log。
- 修正 loop.py 语法错误导致的 tick 全面停摆。

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 774 passed / 1 skipped
```