# App 2.9.0（2026-11-10，MINOR · 工作区零模型）

## 主题

检查/读取/搜索类任务直接走 workspace，零模型调用。

## 改动

- _is_workspace_task
- workspace_auto
- workspace 整运行缓存
- 默认 token 预算 20000
## 验证

- 检查工作区：workspace_auto / quality100 / 二次 cached
- Agent 117 PASS / App 测试 / 全检 / UI E2E
