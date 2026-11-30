# Meta-DGTF App V2.16.200

## 所有权调整

- 移除“由 DSH 接管 Super Agent”选项；SA 统一接管。
- DSH 入口任务固定由 SA 接管（dsh_takeover=true），禁止 DSH 反向接管。
- DSH 仅作为 SA 可调度的执行器；任务由 SA 按本地/DSH/云端/团队/Mission 分配。
- 配置区、动作区、状态标签统一改为 SA 接管/SA 分配。
