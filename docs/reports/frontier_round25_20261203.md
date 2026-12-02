# 前沿路线 · 第 25 轮：本地 GPU 视觉上线（Qwen2.5-VL）

## 问题

- 项目默认本地模型：Qwen2.5-0.5B/1.5B/3B、DeepSeek-R1 蒸馏、Qwen3.6-35B GGUF
- 全部是文本模型，没有 VL 权重
- Qwen 云账户欠费、OpenAI 端点不可达

## 本地方案

- 项目自带 llama.cpp b12811（CUDA DLL）
- 复用 ollama cuda_v12 运行库（cudart/cublas）
- 下载 Qwen2.5-VL-3B-Instruct GGUF：
  - Q4_K_M: 1.8GB
  - mmproj Q8: 0.79GB
- GPU: GTX 1660 Ti 6GB，CUDA0 识别成功
- 取消冗余 torch 安装（用不上）

## 验证

provider: llama_mtmd
- describe: VISION GROUND TARGET 123
- ground: bbox x=39 y=98 w=501 h=32 / center [289.5,114]
- App 端到端：agent 调用 vision_describe
  - 21.4s，返回正确文字

## 当前状态

APP 2.16.472
warnings=[]
pending=0
余额 ¥14.16（已恢复）

## 其他可选方案

1. Qwen 云账户充值后走 DashScope（更快，依赖外网/账户）
2. 更小 SmolVLM-500M（更快，但能力弱）
3. 继续 OCR + DeepSeek 兜底（无 GPU 时）
4. 本地 Qwen2.5-VL-3B（当前已启用，21s/图）