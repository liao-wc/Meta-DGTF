# 前沿路线 · 第 57 轮：P1 n=592 + 审计导出

## P1 自适应 benchmark

- n=592，judge=248 = 41.9%
- 95% CI 38.0–45.9，宽 7.9pp
- stopped: ci_converged
- 累计成本 ¥2.72，单题 ¥0.0046
- 全量线性估算 ¥19.93
- 采样覆盖 592/4332 ≈ 13.7%

## P5 审计导出

- /api/agent/goals?action=audit&format=md
- /api/agent/goals?action=audit&format=csv
- 实测 md/csv 均返回表格；count 正确
- App 2.16.487

## 环境

APP 2.16.487
warnings=[]
pending=0
余额 ¥5.15