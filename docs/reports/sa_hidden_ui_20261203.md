# SA 隐藏界面收口（2026-12-03）

## 背景

用户问“SA 还有哪些隐藏界面”。排查发现两类隐藏：

1. 三个配置页区块被 CSS（`.sa-config-view-hidden{display:none!important}`）和 JS
   （`#sa-ops-hidden` 容器，app.js 负责把非白名单 `.sa-sec` 搬进去）双重隐藏；
2. 若干独立页面只能直接输 URL（`/chatbot`、`/long_task.html`、`/static/_accept.html`、
   `/static/index.v1.html`）。

## 实测结论（隐藏区块可用）

- 临时恢复三块后真实浏览器渲染成功，并显示真实运行数据：
  - 调度台：队列、plan 3/6、子会话 子420–425、角色灯、统一输出正文；
  - 统一总控：自动调度/自检修复、汇聚过程、来源过滤；
  - 本地任务：并发上限、运行中任务。
- 后端接口实测 200：`/api/super_agent/unified/status`、`/timeline`、`/api/agent/local/jobs`。
- 关键坑：仅去掉 `display:none` 不够，`initSuperAgentUnified()` 只在页面加载时可见才启动轮询，
  恢复后需显式调用 `pollSuperAgentUnified()`。

## 隐藏区块清单（`#sa-ops-hidden` 实测枚举 16 项）

```text
sa-memory-observe-sec / sa-console-sec / sa-unified-control-sec / sa-local-jobs-sec
sa-architecture-sec / sa-autonomy-sec / sa-overview-sec / sa-sessions-sec / sa-goal-sec
sa-executor-sec / sa-learning-sec / sa-dsh-actions-sec / sa-dgtf-sec / sa-tasks-sec
sa-backend-status / dsh-health-banner
```

## 本次改动（A+B+C）

- **A/B：新「SA 运行」页（只读观测、按需轮询）**
  - `index.html` 新增 `<section id="sa-run">`，承载 4 个区块：
    调度台 / 统一总控 / 本地任务 / 长任务；
  - Super Agent 面板工具栏新增「SA 运行」按钮（`#sa-run-open`）；
  - `app.js` 新增 `startSaRunPolling()`：打开页面即拉一次，之后每 3s 仅在本页 active 时轮询；
  - `SHEET_TITLES` 增加 `sa-run`；`openSheet('sa-run')` 负责启动轮询/长任务加载。
- **C：清理无价值隐藏区块**
  - 删除 9 个冗余静态区块：architecture / autonomy / overview / sessions / goal /
    executor / learning / dsh-actions / dgtf；
  - 删除 `.sa-config-view-hidden` CSS 规则与其类名引用；
  - 保留 `#sa-ops-hidden` 机制兜底（当前仅剩 3 个动态项）。
- **配置页保持原样**：仍为 6 个可见配置区块，实测 JS 错误 0。

## 验证结果

- 浏览器实测（真实点击/脚本点击）：
  - 「SA 运行」页打开，调度台 feed 高度 650，真实数据渲染；
  - 配置页 box 高度 1227、6 个配置区块、隐藏容器 3 项、`window.__errs=0`；
- 单测：42 passed（engine mount / chat actions / backend impls）；
- 对话回归：基础 12/12 + 扩展 28/28 = 40/40
  （`docs/reports/sa_chat_battery_20261203_223223.json` / `sa_chat_ext_20261203_223452.json`）。

## 回滚方式

- 本次仅改 `dgtf_app/static/{index.html,app.js,style.css}`；
  `git revert <commit>` 或按提交恢复这三个文件即可。
- 后端接口与数据未改动，回滚不影响任务/产物。
