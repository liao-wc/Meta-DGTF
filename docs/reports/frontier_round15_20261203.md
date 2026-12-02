# 前沿路线 · 第 15 轮：SimpleQA 全量阶段进度

## 前沿检索

- SimpleQA 全量成本高（文献 GPTSwarm 全量约 $53）；
- 结论：必须预算门 + 分批 + 断点。

## 阶段进度

```text
done: 22 / 4332（0.5%）
n=22 judge=12 = 54.5%
95% CI: 34.7%–73.1%
stopped: max_batches
```

## 预算观察

```text
20 题约消耗 ¥0.2
若线性外推，全量 4332 约 ¥40+
当前余额 ¥6.67，不适合一次跑全量
```

## 结论

```text
runner 的 checkpoint/预算门已真实工作
全量 benchmark 需要更长周期或更高预算
不能把 n=22 当最终结论
```

## 环境

```text
APP 2.16.459
warnings=[]
pending=0
余额 ¥6.67
```