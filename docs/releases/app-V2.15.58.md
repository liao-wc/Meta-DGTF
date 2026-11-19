# App V2.15.58（2026-11-20）

## 长任务状态 UI + 一键续跑
- 新增 GET /api/super_agent/long/tasks：列出可续跑长任务状态。
- 配置页新增「长任务续跑」面板：id、next/total、任务摘要、续跑/刷新按钮。
- 续跑按钮调用 unified/run 执行「长任务续跑 <id> 确认执行」，展示最终结果。
- 状态目录自动清理：>7 天或超过 200 条。
- 实机：lt-edaeb4d7 1/2 → 续跑 → 长任务完成 2/2。

## 验证
- UI long resume PASS