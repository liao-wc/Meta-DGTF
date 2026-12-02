# AGI 生态闭环 · 第 57 轮：n=400 + 最终答案反思

## 外部评测 n=400

```text
raw exact:        7/400 = 1.8%
extracted exact:168/400 = 42.0%
extracted contains:177/400 = 44.2%
judge:          233/400 = 58.2%
```

趋势：n=250→400，judge 67%→58%，说明小样本高估明显。

## 反思/校验

- run(verify=True)；
- 最终答案后追加 LLM 校验；
- 校验失败则替换为修正答案；
- 审计 verify_corrected；
- App factual 自动路由默认 verify=True；
- API 支持 verify=1。

## 状态

```text
APP 2.16.436
warnings=[]
pending=0
余额 ¥4.91
```

## 测试

```text
35 passed
```