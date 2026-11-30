# 目标第1轮：SA App 链路打通进展

## 本轮优先级：用户对话

### 1) SA unified 对话链路

- 请求：/api/super_agent/unified/run
- 任务：链路自检，只回答 SA链路正常
- 模式：local_only，permission=read-only
- 结果：ok=true，4.865s，backend=mission，owner=SA
- 落库：/api/super_agent/unified/status.latest.id=sa-930e844ce1

### 2) 小SA 对话链路

- 请求：/api/self/chat，文本=查看自我状态
- 结果：ok=true，5.899s，official=deepseek-flash
- 消息落库：seq 2573/2574，kind=chat

### 3) DSH 本对话链路

- 发现 pin 固定旧会话 session-e1e0（11月16日归档），真实当前会话为 session-d339（app后端设计，目标 active）
- 修复 _dsh_pick_session：排除守护/外部验证内部会话，按活跃度自动纠正陈旧 pin
- 修复 _dsh_current_session_id：pin 每120秒后台校验，失败重试3次
- 修复消息接口：RPC 忙时使用当前 pin 会话的 App 归档兜底，不再空白/无限 warming
- 验证：DSH RPC busy 时 /api/dsh/current/messages 返回 session-d339 的 8 条当前历史消息

### 4) 守护链路

- DSH 深度巡检 pending 旧回执已清空（guard receipt timeout）
- 专用守护会话 session-d13，不再投用户当前对话
- Autopilot enabled，120秒本地自检；技术知识/热门话题自动任务运行中

## 当前状态

- App：2.16.211，warnings=[]
- DSH：时段性 rpc_busy，但健康探测快速降级、自动恢复
- 后端：12个全部 owner=SA / managed_by=sa

## 剩余

- DSH 实时消息在“本会话自身占用 Harness”时仍会 busy，兜底可用；下一轮继续验证 UI 实机与隔离会话路径。
- 守护巡检、其他后端（DSH isolated / team / web）下一轮逐项跑通。
