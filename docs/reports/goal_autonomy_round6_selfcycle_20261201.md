# 目标第6轮：self_cycle 纳入 autopilot

## 问题

- self_cycle 之前只在对话关键词触发，autopilot 周期没有。
- 生态闭环缺少周期性自审计/记忆写入。

## 修复

- autopilot 每1800s 跑 self_cycle(light)。
- 新增 action=self_cycle 手动验收入口。
- App 2.16.236。

## 实测

- action=self_cycle ok=true。
- 审计分 95.8 / 48项通过46。
- 写入事实3条。
- 待办5项：4项 owner=sa，1项 DSH MCP 重启 owner=user（保留人工，防中断当前DSH会话）。
- self_messages 新增 self_cycle 反馈。

## 状态

- health 待稳定；12/12 effective。