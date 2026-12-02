# 前沿路线 · 第 23 轮：SA 统一 Key 接入，用 DeepSeek 做多模态

## 用户授权

- Key 在 .env，统一用 SA 的；
- 无环境就装，无需确认。

## Key 探测结论（不输出密钥）

- .env 含 Qwen_API_key / OPENAI_API_KEY / DEEPSEEK_API_KEY 等；
- Qwen(DashScope) 账户欠费（Arrearage）/ 部分模型不存在；
- OpenAI 端点网络超时；
- DGTF_BASE_URL = api.deepseek.com，支持 deepseek-flash / deepseek-v4-pro。

## 采用方案：DeepSeek + OCR

DeepSeek 无原生视觉，因此：
- 图片 → Windows OCR → OCR 文本；
- OCR 文本 + 用户问题 → DeepSeek 文本推理；
- ground_image 仍用 OCR 行 bbox。

## 验证

- provider: deepseek_text / deepseek-flash（从 .env 读取）
- App /api/agent/vision/status：configured=true
- describe_image 输出：VISION GROUND TARGET 123
- ground_image：ocr_fallback bbox x=40 y=104 w=501 h=27

## 桌面点击

- 增加 allow 开关 + desktop_audit.jsonl；
- 受控 Tk 窗口点击测试：窗口激活不稳定，真实点击未验证成功；
- 默认 dry_run=true，真实点击默认关闭（不可夸大）。

## 环境

APP 2.16.468
warnings=[]
pending=0
余额 ¥5.24