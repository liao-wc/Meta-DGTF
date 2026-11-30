# App 2.16.193 自主任务独立页验证

## 变更

- Agent 面板工具栏新增“自主任务”按钮（#sa-mission-open）。
- 自主任务移入独立页 #view-agent-mission，不再出现在 .agent-grid。
- 独立页含“返回 Super Agent”按钮（#sa-mission-back）。

## 无头实机验证

- Agent 面板：mission_in_agent=false；queue_top=249（首屏可见）。
- 点击“自主任务”：active=view-agent-mission；mission_visible=true；back_btn=true。
- 任务队列保持 Agent 面板首屏。

## 截图

![自主任务独立页](app193_mission_page_20261130.png)
