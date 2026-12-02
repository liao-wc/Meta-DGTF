# AGI 生态闭环 · 第 55 轮：n=300 + 审计/路由面板

## 外部评测 n=300

```text
raw exact:        7/300 = 2.3%
extracted exact:137/300 = 45.7%
extracted contains:145/300 = 48.3%
judge:          190/300 = 63.3%
```

趋势：n=100/150 时偏高，n=250/300 回落到 63%–67%，更接近真实水平。

## 面板

- Agent审计；
- 路由统计；
- /api/agent/loop/audit；
- /api/sa/autonomy/routing_stats。

实测：

```text
PAGE audit()/rstats() True
RS total=1857 quality=5
AUDIT count=3 tool_calls=1
```

## 状态

```text
APP 2.16.434
warnings=[]
pending=0
余额 ¥5.50
```

## 测试

```text
33 passed
```