# AGI 生态闭环 · 第 56 轮：n=350 + Agent 运行时限

## 外部评测 n=350

```text
raw exact:        7/350 = 2.0%
extracted exact:150/350 = 42.9%
extracted contains:159/350 = 45.4%
judge:          211/350 = 60.3%
```

趋势：n=250/300/350 稳定在 60%–67%，更接近真实水平。

## Agent 运行时限

- run(deadline_s=150)；
- 每步检查超时；
- 审计 deadline 事件；
- 工具调用记录 elapsed_ms；
- 测试：deadline_exceeded。

## 状态

```text
APP 2.16.435
warnings=[]
pending=0
余额 ¥5.18
```

## 测试

```text
34 passed
```