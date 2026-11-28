# 自主修复闭环：MCP 失败语义（2026-11-29）

## 循环

```text
1. SA 自主创建 test_mcp_failure_semantics.py
2. 运行 pytest → 失败：内层工具失败仍返回 ok=True
3. 修复 mcp_call：解析工具输出 JSON 的 ok
   （协议送达 ok 只代表 RPC 成功，不代表工具成功）
4. 重试：pytest 1 passed
5. goal done，attempts=2
```

## 结果

```text
status：done
attempts：2
substantive：true
layer_runtime：1.0
pytest：1 passed
```

## 意义

```text
SA 自己写回归测试并暴露真实缺陷，
修复后自主循环重试通过，DNT 认定证据有效。
```