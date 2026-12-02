# 前沿路线 · 第 26 轮：本地 GPU 视觉任务集 + P1 阶段进度

## P4 视觉任务集（本地 Qwen2.5-VL 3B）

受控 5 项：
- read_text：ALPHA BETA 42 ✅
- ground_Submit：bbox 命中按钮 ✅
- ground_Cancel：bbox 过大 ❌
- buttons_semantics：3 Submit/Cancel/Help ✅
- shapes：红圆 + 蓝矩形 ✅

结果：4/5 = 80%（CI 37.6–96.4）
延迟：24–41s/图（GTX1660Ti 6GB）
说明：受控简单图，不可与 ScreenSpot-Pro（最佳 18.9%）直接比较。

## P1 SimpleQA 全量阶段

- done: 52 / 4332
- n=52 judge=22 = 42.3%
- cost: ¥0.12 累计，单题 ¥0.0023
- 线性估算全量约 ¥9.96
- stopped: max_batches

## Benchmark 汇总新增

- vision_tasks_local 4/5 = 80%（CI 37.6–96.4）

## 环境

APP 2.16.472
warnings=[]
pending=0
余额 ¥13.91