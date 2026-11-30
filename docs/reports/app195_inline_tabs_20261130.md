# App 2.16.195 内联 Tab 验证

## 变更

- 自主任务、SA可视化移入 Agent 面板内联 tab（data-agent-tab=11/12）。
- 点击后 active 仍为 view-agent，内容直接在按钮下方显示，不跳独立页。
- 删除独立自主任务页。

## 无头实机验证

- agent-grid section 总数：13
- 初始可见：仅 0:agent-sec（任务队列）
- 点击自主任务：active=view-agent，mission_visible=true，父级=agent-grid scroll
- 点击SA可视化：active=view-agent，viz_visible=true，父级=agent-grid scroll
- 任务队列仍在索引0。

## 截图

![SA可视化内联](app195_inline_viz_20261130.png)
![自主任务内联](app195_inline_mission_20261130.png)
