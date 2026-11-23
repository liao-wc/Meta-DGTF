# App V2.16.49（2026-11-23）

## 官方能力接进 SA 本体
- 新增 deepseek_sa.py：SA 自己的官方大脑桥接，不是独立 Chatbot。
- SA 自我聊天：确定性答案之外，优先调用 DeepSeek 官方 Chat Completions（思考 + 工具 + 联网 + 阅读链接）；失败才回退 DSH。
- 显式命令：“官方大脑 / 用官方能力 / 官方视觉看看屏幕”直接走官方 API；屏幕截图以图片输入给 deepseek-flash。
- Self 能力清单新增 official_brain / official_web / official_vision，并新增 GET /api/self/official 状态。
- 官方 API Key 仅服务端读取；使用量/余额只在服务端状态中聚合，不下发 Key。

## 验证
- 官方 Chat Completions 返回实测通过。
- 本地工具 dgtf_status 被官方模型调用通过。
- 联网服务端工具 tool_search 实测生效。
- Chatbot UI（2.16.48）在线、余额、模型能力、流式均已验证。