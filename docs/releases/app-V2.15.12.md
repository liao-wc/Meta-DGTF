# App V2.15.12（2026-11-18）

## SA 人工反馈迁到 SA 面板独立库
- 从人类签署页移除 SA 人工反馈入口/区块。
- Super Agent 面板新增第 11 个库标签「SA 反馈」。
- 与其它 agent 库一致：agent-sec / agent-list / chip / stamp / pill 样式。
- 支持搜索 run_id / 任务 / mode，选择 run 后评级 -1/0/+1 与备注。
- 后端 GET/POST /api/sa/feedback 不变；反馈仍只进入 RL/Q，不影响人类签署。

## 验证
- App 2.15.12
- 其它门禁见本轮最终数字
