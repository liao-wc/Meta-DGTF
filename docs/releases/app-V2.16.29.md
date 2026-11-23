# App V2.16.29（2026-11-23）

## 完全自主·自学习循环
- 新增 self_curriculum.py：每 180 秒选择一个安全学习主题并实际执行。
- 主题轮换：本机盘点 / 工具能力 / 代码证据 / 记忆 / 技能库 / 环境健康。
- 每次学习写入 learning_notes.jsonl、Self journal，并把活动反馈推到「SA 发给我的消息」聊天窗口。
- 接入 AutonomyLoop.tick；autonomy 停止/暂停时学习同步停止。
- 每日最多 48 次；只读观察，不安装软件、不修改系统、不合并代码。
- API：GET /api/self/learning；POST start/stop/run_now。

## 边界
- 危险学习/写系统动作仍需批准；自主范围限定为只读观察、能力复查、代码/证据阅读和技能状态复查。