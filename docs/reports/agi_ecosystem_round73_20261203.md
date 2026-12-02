# AGI 生态闭环 · 第 73 轮：官方口径 n=100 + 置信区间

## A5 官方 prompt n=100

```text
offset 500
exact:     4/100 = 4%
contains: 49/100 = 49%
judge:    62/100 = 62%
95% CI:   52.2%–70.9%
```

## 三个官方子集对比

```text
n=20  offset 400: judge 15%
n=50  offset 450: judge 30%
n=100 offset 500: judge 62%
合并 n=170:       judge 47.1%（CI 39.7%–54.5%）
```

结论：

- 子集难度差异极大；
- 47% 是目前官方口径的保守合并估计；
- 不能挑 n=100 的 62% 当总体水平。

## Benchmark 汇总

新增 scripts/benchmark_summary.py：

```text
internal_loop 38: 37/38 = 97.4%（CI 86.5–99.5）
old judge n=400: 58.2%（CI 53.4–63.0）
official combined n=170: 47.1%（CI 39.7–54.5）
```

## 状态

```text
APP 2.16.443
warnings=[]
pending=0
余额 ¥10.91
```

## 测试

```text
38 passed
```