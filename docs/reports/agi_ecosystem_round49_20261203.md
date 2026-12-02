# AGI 生态闭环 · 第 49 轮：SimpleQA n=50

## 结果

```text
n=50
exact:    3/50 = 6.0%
contains: 39/50 = 78.0%
judge:    43/50 = 86.0%
```

## 说明

- 官方公开 SimpleQA CSV；
- 三组：offset 0-9、10-19、20-49；
- LLM grader 判事实正确；
- 不是 OpenAI 官方 grader；
- n=50 仍是小子集。

## 观察

- judge 86%：事实内容大多正确；
- exact 6%：答案格式/长度仍是明显短板；
- contains 78%：多数答案包含正确实体但夹带解释；
- 工具使用以 web_search 为主，少数 web_fetch。

## 当前状态

```text
APP 2.16.425
warnings=[]
pending=0
余额 ¥8.51
```

## 下一步

- 短答抽取评测；
- n=100；
- 工具错误恢复更多场景；
- App 自动路由成功率统计。