# 真实测试集回归与修复（2026-11-28 · 最新）

## 结果

```text
768 passed, 1 skipped, 32 subtests passed
```

## 最近修复

- 混合预算/成本感知测试新增。
- 浏览器 fast_plan 恢复显式“用浏览器打开”为 browser_open，
  同时保留 browser_goto / browser_flow。
- 动态 token/延迟预算接入历史成本。

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 768 passed / 1 skipped
```