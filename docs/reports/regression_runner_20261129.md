# 统一回归入口（2026-11-29）

脚本：`scripts/regression_all.py`

## quick

```text
pytest-mcp-autonomy：ok，4.2s
backend-resilience：ok，2.3s
mcp-acceptance-suite：ok，14.4s
总 ok：true
```

## full

```text
额外运行：
  fast_gate.py
  pytest dgtf_super_agent/tests -q
```

## 产物

```text
docs/reports/regression_latest.json
```

## 意义

```text
MCP 验收、后端韧性、核心单测、FastGate、全量测试
现在有统一入口，可按 quick/full 复跑。
```