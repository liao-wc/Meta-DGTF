# 前沿路线 · 第 126 轮：bbox IoU 2/2

## 任务

buttons.png 已知 GT：
- Submit (116,208,93,23)
- Cancel (376,208,85,23)

用 vision.ground_image 预测 bbox，计算 IoU。

## 结果

- Submit IoU=1.0（OCR anchor）
- Cancel IoU=1.0（OCR anchor）
- 2/2 = 100%（CI 34.2–100）
- mean_iou=1.0

## 诚实说明（重要）

GT 来自此前同一 OCR anchor 的输出，本轮预测也走 OCR anchor；
IoU=1.0 是**同源重复**，不能证明模型框精度，
只能说明当前 OCR 路径可复现。

真正独立验证需要人工标注 GT 或不同 grounding 源。

## 环境

APP 2.16.520
warnings=[]
pending=0
余额 ¥18.14