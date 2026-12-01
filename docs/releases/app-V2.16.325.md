# Meta-DGTF App V2.16.325

## 槽位泄漏自愈

- 槽位等待上限 180s→20s，避免泄漏时所有对话长眠。
- 新增 /api/agent/local/reconcile 强制重置任务键与槽位。
- 真实验证：对话恢复。
