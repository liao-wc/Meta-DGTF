# 前沿路线 · 第 20 轮：桌面 OCR 定位（P3/P4 最小闭环）

## 前沿检索

- GroundNext-7B / Qwen2.5-VL：桌面 GUI grounding，需 GPU；
- DeepSeek-VL2：需 Replicate/本地推理；
- 本机无 torch/transformers/ollama，无法本地跑 VLM。

## 能做的

- PIL ImageGrab 截活动窗口；
- winocr（中文包）OCR；
- 中文单字被拆词 → 按行合并匹配；
- 返回目标文字坐标（dry-run）。

## 验证

受控 Tk 窗口：
- 文本：桌面操作测试目标
- OCR 行合并匹配成功
- LOCATE True [698.0, 363.0]
- 默认 dry-run；真实点击需 desktop_allow.json click_enabled=true

## 限制

- 不是 VLM，不能理解图标/布局语义；
- 只有中文 OCR 包；
- 真实点击默认关闭。

## 环境

APP 2.16.465
工具 38
warnings=[]
pending=0
余额 ¥5.96