# App 2.16.192 任务队列首屏修复验证

## 根因

`sa-mission-sec` 被 `insertBefore` 到 `#view-agent .agent-grid.scroll` 的第一格，
自主任务块把任务队列/正在执行挤出首屏。

## 修复

- 自主任务移到 `.agent-grid` 之前（`#view-agent` 直属）。
- 默认折叠，仅保留标题/展开/刷新；点击展开并记忆偏好。
- CSS：`.sa-mission.collapsed > :not(.sa-mission-head){display:none}`。

## 无头实机验证（App 2.16.192）

- mission_class: agent-sec sa-mission collapsed
- mission_height: 40px
- mission_parent: view-agent
- agent-grid_top: 308
- queue_top: 319（首屏可见）
- grid_first_child: agent-sec（任务队列）
- 截图：docs/reports/app192_task_queue_layout_20261130.png

## 结果

任务队列 200 项直接显示在首屏；自主任务可一键展开。
