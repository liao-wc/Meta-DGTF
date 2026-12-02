# 前沿路线 · 第 30 轮：CI 收敛 n=172 + 图标 grounding 基线

## P1 自适应 benchmark

- n=172，judge=73 = 42.4%
- 95% CI 35.3–49.9，宽 14.6pp
- stopped: ci_converged
- 累计成本 ¥0.71，单题 ¥0.0041
- 全量线性估算 ¥17.76

说明：余额 ¥12.84 < 全量估算，继续按预算分批。

## P4 非文字图标 grounding

受控图：红圆、蓝方、绿三角
- red circle: 48.3s，bbox 命中 ✅
- blue square: 46.7s，bbox 覆盖蓝+绿，中心偏离 ❌
- 1/2

结论：
- 文字控件 OCR 锚定 0.1–0.2s；
- 非文字图标仍依赖 VLM，约 47–48s 且 bbox 偏大。

## 环境

APP 2.16.474
warnings=[]
pending=0
余额 ¥12.84