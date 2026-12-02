# AGI 生态闭环 · 第 52 轮：n=150 + App 短答最终回答

## 外部评测 n=150

```text
raw exact:        6/150 = 4.0%
extracted exact: 83/150 = 55.3%
extracted contains:89/150 = 59.3%
judge:          119/150 = 79.3%
```

数据：SimpleQA 公开 CSV offset 0-149。

## App 最终回答

- agent_loop 增加 LLM 短答抽取；
- App 自动路由 final 使用 answer_short + 全文；
- 实测：

```text
Q: Who received the IEEE Frank Rosenblatt Award in 2010?
answer_short: Michio Sugeno
```

## 状态

```text
APP 2.16.428
warnings=[]
pending=0
余额 ¥7.14
```

## 测试

```text
33 passed
```

## 结论

```text
judge 79.3%：n=150 比 n=100 更可信，但仍非官方 grader
抽取 exact 55.3%：格式层改善明显
短答字段已在 App 实测