# 真实测试集回归与修复（2026-11-29 · 最新）

## 结果

```text
781 passed, 1 skipped, 32 subtests passed
```

## 覆盖增量

- MCP 内层失败语义（SA 自主补测）
- 桌面 MCP open_path / close / hotkey
- 混合系统 MCP 臂
- 联网搜索 / API / 下载
- 审计链 / 后台异常 / 混合成本

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 781 passed / 1 skipped
```