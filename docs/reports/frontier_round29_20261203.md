# 前沿路线 · 第 29 轮：自适应 benchmark 早停

## 前沿检索

- Knowing When to Stop：贝叶斯最优停止评估；
- 序贯评估：置信区间收敛即停，避免无效样本。

## 新能力

- simpleqa_full_runner --ci-width N
- 每批后计算 Wilson 95% CI 宽度
- 宽度 <= 阈值 → stopped=ci_converged
- 同时保留 cost_total / cost_per_question / estimated_full_cost

## 结果

- n=112，judge=49 = 43.8%
- 95% CI 34.9–53.0，宽 18.1pp
- stopped: ci_converged
- 累计成本 ¥0.44，单题 ¥0.0039
- 全量线性估算 ¥16.89

说明：余额 ¥13.23，不足全量估算；按预算门不硬跑全量。

## 环境

APP 2.16.474
warnings=[]
pending=0
余额 ¥13.23