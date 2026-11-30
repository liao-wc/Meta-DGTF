# Meta-DGTF App V2.16.204

## 守护隔离

- SA 守护巡检改用专用 DSH 会话（sa_guard_session.json）。
- 不再把 /goal resume、巡检任务、全权限 preset 投进用户当前 DSH 对话。
- 守护会话创建失败则本轮跳过，不回退当前会话。
