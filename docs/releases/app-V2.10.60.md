# App V2.10.60 发布说明

日期：2026-11-11
主题：Super Agent 实机接管、自学习闭环、App 体验与无头运行

## 主要变化

- App 一键载入当前 DSH 对话并实时显示（与 DSH GUI 同一 session）
- 无验收动作 30 秒后自动切 DSH 实时视图
- 顶部 Super Agent 实时状态条：mode / active / 技能 / 执行器 / 待办
- self_check 统一自检；queued 时自动拉起 mission worker
- active 远程连续任务成功；路由不一致自动回滚 shadow
- active 新增最近 10 次窗口指标
- 技能库按唯一步骤合并、丢弃空步骤：35→10，容量 50
- 改进动作提取、完成、写入长期记忆、进入执行上下文
- 首屏运行写入 SA EML/self_learning/技能/Critique；README 摘要确定性回答
- 可见操作流程截图与“进入新版本”实机流程
- 固定浏览器单实例、最大化、不置顶、跨 App 重启保持
- 后台命令统一无头（CREATE_NO_WINDOW）

## 验证

- 单元测试 6/6
- App 全检
- Super Agent E2E
- v2main UI E2E
- 固定浏览器实机验收（8765）
