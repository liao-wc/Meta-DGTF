# SA 前沿路线图（不限轮次）

## 当前能力

- P4：DeepSeek OCR-text 多模态管线（provider=deepseek_text）
- P3：桌面 OCR 定位（dry-run），真实点击默认关闭
- 工具 40
- 浏览器 9/9、重构 10/10、requests 4/4
- 内部 54 任务：98.1%
- 官方口径 n=370：49.5%（CI 44.4–54.5）
- App 2.16.468，health=[]，pending=0，余额 ¥5.24

## 关键事实

- DeepSeek 无原生视觉，多模态 = OCR 感知 + DS 推理；
- Qwen 欠费，OpenAI 不可达；
- 不是 VLM 原生视觉。

## 下一步

- P3：桌面点击激活稳定性/审计；
- P1：官方 benchmark 按预算继续；
- P5：审计面板；
- 视觉：等待 Qwen 账户恢复或 GPU。