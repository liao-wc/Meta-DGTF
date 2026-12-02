# SA 前沿路线图（不限轮次）

## 当前能力

- P4：VLM provider 抽象 + OCR 兜底；无 VLM 资源
- P3：浏览器/桌面 OCR 定位（dry-run）
- 工具 40
- 浏览器 9/9、重构 10/10、requests 4/4
- 内部 54 任务：98.1%
- 官方口径 n=370：49.5%（CI 44.4–54.5）
- App 2.16.466，health=[]，pending=0，余额 ¥5.80

## 阻塞

- 真 VLM 需要 GPU 或视觉 API key；
- 当前只有 OCR 文字锚点，不能理解图标/布局。

## 下一步

- 用户提供 VLM key 后接入 Qwen-VL；
- 桌面真实点击 allow + 审计；
- P5 审批审计面板；
- P1 按预算继续。