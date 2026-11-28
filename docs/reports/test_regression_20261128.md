# 真实测试集回归与修复（2026-11-29 · 最新）

## 结果

```text
779 passed, 1 skipped, 32 subtests passed
```

## 新增覆盖

- MCPClient 字符串命令 + args 拼接
- 桌面 MCP Server 工具/真实窗口
- SA 原生 mcp_call fast_plan
- 审计链/后台异常/混合成本回归

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 779 passed / 1 skipped
```