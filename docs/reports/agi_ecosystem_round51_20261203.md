# AGI 生态闭环 · 第 51 轮：SimpleQA n=100 + 短答字段

## 外部结果（n=100）

```text
raw exact:        4/100 = 4.0%
extracted exact: 60/100 = 60.0%
extracted contains:64/100 = 64.0%
judge:           84/100 = 84.0%
```

数据：SimpleQA 公开 CSV offset 0-99。

## App 短答字段

factual 问题新增 `answer_short`：

```text
Q: Who received the IEEE Frank Rosenblatt Award in 2010?
answer_short: Michio Sugeno
```

## 路由状态

近 7 天：

```text
done    1744
error     71
running   37
```

## 状态

```text
APP 2.16.426
warnings=[]
pending=0
余额 ¥7.60
```

## 测试

```text
32 passed
```

## 结论

```text
judge 84%：内容正确率可用
抽取 exact 60%：格式层大幅改善
raw exact 4%：仍说明原始回答不够短
n=100 仍不是官方 grader