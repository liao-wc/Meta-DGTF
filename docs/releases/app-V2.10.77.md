# App V2.10.77（2026-11-11，PATCH · 统一输出收口）

## 改动

- 移除底部内联 DSH 面板，只保留统一 DSH 会话输出。
- 统一输出顶部显示最近目标轮次状态与目标执行结果。
- DSH token 估算改为基于最近 200 个事件（思考/工具输入/结果）。
- 内联 Agent 标签改为 Super Agent 当前会话。
- 亮色 DSH 视图对比度验收。

## 验证

- App 全量验收：PASS
- 统一输出：PASS
- 目标状态/结果：PASS
- 内联面板移除：PASS
- DSH 事件用量估算：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
