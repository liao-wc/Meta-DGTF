# 前沿路线 · 第 28 轮：OCR 锚定 + VLM 兜底 grounding

## 前沿检索

- OpenAdapt Grounding：OCR 文本锚定 + 裁剪；
- 小元素 <32px 用 cropping 可显著提升；
- 结论：文字目标先 OCR，图标/非文字再走 VLM。

## 新策略

ground_image:
1. OCR 行合并匹配目标文字 → 直接返回 bbox（ocr_anchor）
2. 未命中 → Qwen2.5-VL（image-min-tokens 1024）兜底

## 结果（5/5）

- read_text        23.7s  llama_mtmd
- ground_Submit     0.2s  ocr_anchor
- ground_Cancel     0.1s  ocr_anchor
- buttons_semantic 35.8s  llama_mtmd
- shapes           24.0s  llama_mtmd

Grounding 从约 70s 降到 0.1–0.2s（文字目标）。

## 环境

APP 2.16.474
warnings=[]
pending=0
余额 ¥13.65