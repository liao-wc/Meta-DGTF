# AGI 生态闭环 · 第 50 轮：短答抽取 + 路由统计

## 1) 短答抽取

对 n=50 已生成答案做 LLM 短答抽取，再计算 exact：

```text
raw exact:       3/50 = 6.0%
extracted exact:34/50 = 68.0%
judge:          43/50 = 86.0%
```

结论：内容正确率与答案格式质量差距明显；抽取层可把 exact 从 6% 提到 68%。

## 2) App 路由统计

近 7 天：

```text
总计 1852
sa_tool     1426
sa_direct    248
unknown      140
dsh           37
agent_loop     1
```

说明：agent_loop 自动路由刚接入，样本还少。

## 状态

```text
APP 2.16.425
warnings=[]
pending=0
余额 ¥8.35
```

## 下一步

- n=100 外部评测；
- 自动路由成功率/质量统计；
- 把短答抽取用于 App 最终回答。