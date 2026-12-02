# 前沿路线 · 第 31 轮：颜色/形状图标 grounding 7/7

## 前沿检索

- 颜色分割 + 形状检测可用于图标/标志；
- Screen2UI：像素级 UI 层级生成；
- 结论：文字用 OCR，纯色/形状图标用颜色形状启发，其余 VLM。

## 新能力

ground_image 顺序：
1. OCR 文字锚定
2. 颜色/形状启发（red/blue/green/yellow/purple + circle/square/triangle/rectangle）
3. Qwen2.5-VL 兜底

## 结果（7/7）

- read_text          18.3s  llama_mtmd
- ground_Submit       0.2s  ocr_anchor
- ground_Cancel       0.1s  ocr_anchor
- buttons_semantic   25.7s  llama_mtmd
- shapes             17.1s  llama_mtmd
- ground_icon_red     0.2s  color_shape
- ground_icon_blue    0.06s color_shape

## 环境

APP 2.16.475
warnings=[]
pending=0
余额 ¥12.65