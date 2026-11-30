# Meta-DGTF App V2.16.212

## 本轮目标修复

- DSH pin 自动纠正：排除守护/外部验证内部会话；陈旧的 e1e0 pin 自动切到当前 d339。
- DSH 本对话消息兜底：RPC 忙时读取当前 pin 会话的 App 归档，不再空白/无限 warming。
- 用户消息读取优先：用户当前对话的 session/list / session/page 使用优先 RPC 锁，后台任务快速让路。
- 热话题库重试风暴修复：
  - hot_topics.json 仍新鲜时直接认账，不重复派发。
  - DSH 忙导致失败时 10 分钟退避，不再每 120 秒失败重试。
  - 失败反馈 30 分钟最多一条。
