# Meta-DGTF App V2.16.213

## 不要所有任务都交给 DSH

- 简单本地动作（文件/目录/命令/状态/测试）优先 actions / planned_actions / engine / mission。
- 只有显式 DSH、浏览器/GUI、隔离会话、复杂代理、项目分析、代码修复等任务才把 DSH 提前。
- DSH 继续作为兜底执行器，仍使用隔离会话。

## 守护 tick 稳定化

- DSH busy/rpc_busy 时跳过 full_access、goal_resume、jobs 扫描、main session restore、deep health heal。
- watchdog tick 从 44 秒降到秒级。

## 热话题退避

- 文件新鲜直接认账；失败 10 分钟退避；失败反馈 30 分钟一条。
