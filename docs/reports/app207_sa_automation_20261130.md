# App 2.16.207 SA自动化：修复/代理/知识/热门话题

## 自动化策略

- 修复：安全提案自动确认 + 自动修复 + fast_gate/验收；高风险人工。
- 代理：SA 自动分配本地/DSH 隔离/团队。
- 技术知识检索与学习：Autopilot 自动执行，写入 SA 消息框。
- 热门话题库：新增 hot_every=21600 秒自动调度，投专用守护会话，不占用户 DSH 对话。

## 新增状态

- /api/agent/autopilot.automation：repair/delegate/knowledge_retrieval/learning/hot_topics。
- 反馈类型标签：SA自检/DSH巡检/技术知识/热门话题/自动代理修复。

## 说明

- 所有动作仍受 fast_gate/验收/安全策略约束。
- 高风险、安全、凭据、权限类保持人工确认。
