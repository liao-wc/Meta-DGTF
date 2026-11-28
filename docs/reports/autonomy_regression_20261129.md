# 自主循环跑统一回归（2026-11-29）

## 目标

```text
运行命令：python scripts/regression_all.py
```

## 结果

```text
status：done，attempts：1
substantive：true
layer_runtime：1.0

输出：
  ok：true，mode：quick
  pytest-mcp-autonomy：ok，2.9s
  backend-resilience：ok，1.9s
  mcp-acceptance-suite：ok，13.1s
```

## 意义

```text
SA 不只会跑单测，还能自主跑统一验收链，
结果被 DNT 认定为机器可核验证据。
```