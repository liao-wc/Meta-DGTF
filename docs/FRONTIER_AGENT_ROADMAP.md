# SA 前沿路线图（不限轮次）

## 当前能力

- P4：本地 GPU Qwen2.5-VL-3B（llama.cpp mtmd）已上线
- P3：UIA 桌面读/输入/点击/关闭闭环
- 工具 44
- 浏览器 9/9、重构 10/10、requests 4/4
- 内部 54 任务：98.1%
- 官方口径 n=370：49.5%（CI 44.4–54.5）
- App 2.16.472，health=[]，pending=0，余额 ¥14.16

## 视觉栈

- llama.cpp b12811 CUDA + Qwen2.5-VL-3B Q4
- provider=llama_mtmd
- 约 19–22s/图（GTX1660Ti 6GB）
- 支持 describe + grounding bbox

## 下一步

- P4：视觉任务集（截图问答/图标定位）
- P3：更多 UIA 应用任务
- P1：官方 benchmark 按预算继续
- P5：审计面板