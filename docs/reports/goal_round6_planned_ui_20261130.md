# 目标第6轮：规划链与 UI 全链路

## planned_actions

- Fake planner 受控实跑：自然语言 → 规划 JSON → parse → 白名单 → 执行。
- 安全用例：越界 docs/x.md 被白名单拒绝。
- test_planned_actions_backend.py：3 passed。

## UI 实机冒烟

- Headless Edge 打开 App。
- 小SA 消息框 49 条，最新自我反馈可见。
- Agent/DSH 入口存在，无 JS 错误。

## 当前覆盖

- 12 后端：11 effective available；planned_actions 已单测覆盖，DSH 有 headless fallback。
- 用户对话、守护、小SA、消息箱均可用。
