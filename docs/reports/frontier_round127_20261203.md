# 前沿路线 · 第 127 轮：独立 GT bbox IoU 1/2

## 方法

用 PIL 渲染 “Alpha”/“Beta” 两个文字，
以字体度量 textbbox 作为**独立 GT**（非 OCR 输出），
再跑 vision.ground_image，计算 IoU。

## 结果

- Beta：ocr_anchor，IoU=0.9495 ✅
- Alpha：OCR 未命中 → VLM 回退，bbox 完全错位，IoU=0.0 ❌
- 1/2 = 50%（CI 9.5–90.5），mean_iou=0.4748

## 结论（真实负结果）

- 上一轮 IoU=1.0 的同源问题被消除后，暴露 real 弱点：
  同一字体、同一渲染，OCR anchor 对 Alpha 漏检
- VLM 回退在无 OCR 锚点时框错，不可依赖
- OCR anchor 的阈值/字体泛化需要修

## 环境

APP 2.16.520
warnings=[]
pending=0
余额 ¥18.14