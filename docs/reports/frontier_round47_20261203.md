# 前沿路线 · 第 47 轮：P1 n=382 + 动态浏览器任务

## P1 自适应 benchmark

- n=382，judge=162 = 42.4%
- 95% CI 37.6–47.4，宽 9.8pp
- stopped: ci_converged
- 累计成本 ¥1.59，单题 ¥0.0042
- 全量线性估算 ¥18.19
- 余额 ¥7.72 < 估算，不硬跑全量

## P3 动态浏览器任务

Fixture：JS 输入过滤 + 异步 fetch
- type #q = beta → Alpha 隐藏、Beta 保留
- click #load → 700ms 后 LOADED:42
- 结果 ok=true，11.6s
- 文本命中 LOADED:42 / Beta，Alpha 不出现
- http server 已关闭

browser_dynamic：1/1 = 100%（CI 20.7–100）

## Benchmark 汇总

- simpleqa_full_adaptive：n=382 42.4%
- browser_dynamic：1/1

## 环境

APP 2.16.484
warnings=[]
pending=0
余额 ¥7.72