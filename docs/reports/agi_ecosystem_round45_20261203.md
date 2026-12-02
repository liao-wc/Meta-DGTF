# AGI 生态闭环 · 第 45 轮：外部 benchmark 首跑

## benchmark

- OpenAI SimpleQA 官方公开 CSV；
- 公开地址：https://openaipublic.blob.core.windows.net/simple-evals/simple_qa_test_set.csv；
- 取前 10 题（可复现 offset=0）；
- 双口径：strict exact / contains。

## 结果（n=10）

```text
exact:    1/10 = 10.0%
contains: 9/10 = 90.0%
elapsed: 约 7 分钟
```

## 观察

- 回答内容大多正确，但过于冗长，strict exact 偏低；
- 工具使用：web_search / web_fetch；
- 1 题未给出答案（第 5 题，多步检索后空回答）；
- 这是公开数据子集，不是官方 grader。

## 当前状态

```text
APP 2.16.422
warnings=[]
pending=0
余额 ¥9.34
```

## 结论

```text
外部 benchmark 已开始
n=10 样本太小，不能外推
下一步 n=50 + 官方 grader / 短答格式