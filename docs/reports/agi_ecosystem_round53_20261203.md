# AGI 生态闭环 · 第 53 轮：n=200 + factual 自动路由

## 外部评测 n=200

```text
raw exact:        6/200 = 3.0%
extracted exact:106/200 = 53.0%
extracted contains:112/200 = 56.0%
judge:          150/200 = 75.0%
```

数据：SimpleQA 公开 CSV offset 0-199。

## App factual 自动路由

- 修复 `(?i)` 正则异常；
- factual 问题在 direct LLM 之前走 agent_loop；
- final 改为“短答 + 全文”；
- 实测：

```text
executor=agent_loop
Michio Sugeno

2010年IEEE ... 全文
```

## 状态

```text
APP 2.16.432
warnings=[]
pending=0
余额 ¥6.55
```

## 测试

```text
33 passed
```

## 结论

```text
外部 judge 75%：n=200 比 n=150 更可信，仍非前沿
抽取 exact 53%：格式层仍可改进
factual 自动路由已真实生效