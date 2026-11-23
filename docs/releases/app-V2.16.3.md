# App V2.16.3（2026-11-23）

## 总守护巡检：自动闭环 + 安全提案修复
- 移除 Agent 面板「DSH 接管：闭环 + 修复」按钮；该能力改为总守护巡检自动执行。
- 总守护巡检每 10min 调 `/api/agent/autopilot/action {"action":"cycle"}`：
  - App 侧后台线程执行安全提案自动确认 + 修复（fast_gate/验收仍由 autofix 内部把关）；
  - 周期学习/项目审视/自提案保持原节流；高风险/不确定项仍留人工；
  - HTTP 立即返回，不阻塞巡检；状态 autopilot_cycles / 事件 autopilot_cycle。
- `_autopilot_cycle(force=True)` 允许总守护触发，即使 autopilot 线程关闭。

## Agent 面板
- 「修复提案」tab 移到「消费者结果」后面，技术知识/会话/产物等顺延；
  任务组映射同步调整；移除 DSH 接管按钮。

## 验证
- node --check app.js / py_compile server.py / guard 单测；
- 重启后 autopilot cycle 接口与总守护事件实测。
