# App V2.16.24（2026-11-23）

## 自我模型面板：背景统一 + SA 消息窗口
- 自我模型正文/迭代记录去掉深色卡片，背景与页面一致。
- 新增「SA 消息」交互窗口：用户可给 SA 发消息，SA 可以主动推送消息。
- 消息持久化到 dgtf_memory/self/messages.jsonl。
- API：GET /api/self/messages、POST /api/self/chat、POST /api/self/messages/push。
- UI 每 4 秒轮询主动消息；输入框发送后等待 SA 回答。

## 入口
左侧 Super Agent → Super Agent 配置 → 向下滚动到「自我模型」，在该区块底部。