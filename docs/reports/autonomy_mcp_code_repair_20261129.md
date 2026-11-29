# SA 用 MCP 修复真实测试代码（2026-11-29）

## 受控链路

```text
1. 初始 tmp/test_mcp_repair_probe.py：
   self.assertEqual(1, 2)
2. MCP修测试代码：
   mcp__sa-meta-dgtf__sa_file_write 重写为 assertEqual(1, 1)
   → done，attempts 1
3. MCP跑测试回归：
   mcp__sa-desktop__desktop_shell 运行 pytest
   → done，attempts 1
```

## 结果

```text
pytest 直接复跑：1 passed
两份目标均由 MCP 证据支撑，DNT 认定 substantive。
```

## 意义
```text
SA 能在自主循环里：
用自身文件 MCP 修改测试代码 → 用桌面 MCP shell 跑 pytest 验证，
完成代码级修复闭环。
```