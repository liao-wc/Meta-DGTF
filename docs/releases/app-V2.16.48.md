# App V2.16.48（2026-11-23）

## DeepSeek 官方全能力 Chatbot
- 新增 deepseek_official.py：直接调用 https://api.deepseek.com/chat/completions。
- 模型：deepseek-flash（V4.1-Flash，文本+图片）与 deepseek-v4-pro；读取 /models 真实能力与 /user/balance。
- 支持：思考模式/推理强度、流式 SSE、JSON 模式、函数工具调用、图片 base64 输入。
- 官方服务端工具：deepseek_web_search（联网/深度思考搜索）、deepseek_read_url（阅读链接）。
- 官方独立工具 API：Search / Fetch；本地工具 API：dgtf_status、read_text_file、list_directory、search_local_text、get_system_info、deepseek_search、deepseek_fetch。
- 新增 /chatbot 页面：模型选择、能力矩阵、余额、思考/流式/联网/阅读链接/本地工具/JSON/图片；支持 Ctrl+Enter。
- 新增 API：GET /api/deepseek/status|tools|search|fetch；POST /api/deepseek/chat|chat_stream|tools/execute。
- API Key 只在服务端读取，不进入浏览器；Chatbot POST 走 CSRF。

## 验证
- 官方 /models 200，两个模型。
- Chat Completions 实测返回中文回答。
- 函数工具 dgtf_status 实测被模型调用。
- Web Search 服务端工具实测 tool_search=3，返回能力说明。
- 流式端点 SSE 实测逐块输出。
- Chatbot UI 实测“在线 / 余额 / 模型能力 / 发送 / 流式”通过。