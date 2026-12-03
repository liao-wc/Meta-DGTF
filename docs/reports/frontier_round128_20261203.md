# 前沿路线 · 第 128 轮：修复 OCR 锚点漏检（独立 IoU 50%→100%）

## 根因

OCR 将 “Alpha” 识别为 “AIpha”（大写 I 代替 l），
精确子串匹配失败，grounding 回退到 VLM，框错。

## 修复

1. OCR 未命中时 2× 放大重试（单独不够，AIpha 仍错）
2. _ocr_match 增加 difflib 模糊匹配：
   - 目标长度 ≥4
   - 相似度 ≥0.8
   - bbox 沿用 OCR 原框

## 结果

独立 GT（字体度量）：
- Alpha IoU=0.926（OCR 置信）
- Beta IoU=0.999
- 2/2 = 100%（CI 34.2–100）
- mean_iou=0.9627

对比上一轮：1/2、mean 0.4748 → 2/2、mean 0.9627。

## 发布

APP 2.16.521
warnings=[]
pending=0
余额 ¥17.59

## 限制

- 模糊阈值 0.8 可能在短标签上误匹配
- 仅两例独立 GT，统计意义弱
- VLM 回退框错问题本身未修，只是不再触发