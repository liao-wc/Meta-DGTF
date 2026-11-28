# App V2.16.50（2026-11-23）

## SA 官方能力接入修正
- 修复“官方视觉看看屏幕”被本地视觉抢先处理的问题：显式官方命令现在优先走 deepseek_sa.screen_answer。
- 官方视觉截图不再把 base64 回传给前端，只返回 ok/path/width/height/bytes 元数据。
- SA 自我聊天回退顺序：确定性回答 → DeepSeek 官方大脑（工具/联网/视觉）→ DSH。
- 实测官方视觉能描述当前浏览器工作台与 Chatbot 界面。