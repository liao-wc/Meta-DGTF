# 前沿路线 · 第 21 轮：视觉 Provider 抽象与 OCR 兜底

## 前沿检索

- Qwen-VL / DashScope OpenAI-compatible 视觉接口；
- GroundNext-7B（Qwen2.5-VL）桌面 grounding，需 GPU；
- DeepSeek-VL2 需 Replicate/本地推理；
- 本机无 torch/transformers/ollama、无视觉 API key。

## 新能力

- vision.provider_status：环境变量/vision_config.json
- describe_image：VLM 优先，OCR 兜底
- ground_image：VLM bbox 优先，OCR 行合并 bbox 兜底
- agent 工具：vision_describe / vision_ground（工具数 40）

## 基线证据

- provider.configured = false
- OCR fallback：
  - text: VISION GROUND TARGET 123
  - bbox: x=40 y=106 w=529 h=28
- 结论：没有 VLM，只有“OCR 文字锚点 grounding”。

## 环境

APP 2.16.466
warnings=[]
pending=0
余额 ¥5.80