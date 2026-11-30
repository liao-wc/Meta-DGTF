# App 2.16.194 入口统一验证

## 变更

- Agent 面板任务栏同排新增：自主任务、SA可视化。
- 删除重复入口“概览”（#viz-quick-btn 已移除）。
- 自主任务独立页工具栏统一为：返回 / 刷新 / 参数说明。

## 无头实机验证

- tabs：任务队列 … SA 反馈 / 自主任务 / SA可视化
- overview按钮存在：false
- 任务队列 top=279，首屏可见：true
- 点击自主任务：active=view-agent-mission，back=true，refresh=true
- 点击SA可视化：active=sa-viz

## 截图

![Agent同排按钮](app194_agent_tabs_20261130.png)

![自主任务独立页](app194_mission_page_20261130.png)
