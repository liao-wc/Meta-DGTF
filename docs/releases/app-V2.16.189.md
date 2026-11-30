# Meta-DGTF App V2.16.189

## 新增

- App 自动化验收入口：`?sa_autotest=1` 时先切 Super Agent 模式再 startRun；
  用于 Browser MCP 键盘超时下的 UI 发送验收（仅 127.0.0.1）。
- Browser MCP 新增 `page_keypress` / `sa_browser_page_keypress`、`tabs_recover`。
- Mission 首轮规划预算 `plan_budget_s`（默认25s），超时 blocked/plan_timeout。
- 余额低阈值守卫：远程余额低时远端降级本地；真实402用注入演练。
- self_kernel continuity/task_stats/limits 快照。

## 说明
```text
普通模式未动；云端/混合策略保持。
```