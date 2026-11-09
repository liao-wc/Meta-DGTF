# App 2.4.2（2026-11-10，PATCH · Super Agent 工作台）

## 主题

App 2.4.1 → 2.4.2：把 Super Agent 的交互、观测与审计能力收进 App 工作台。

## 改动

- Super Agent 能力清单：38+ 功能 / 70+ 工具可视化。
- Git 概览：工作区状态与最近提交。
- 工具调用明细导出。
- 浏览器通知开关。
- 图片/视频内联预览。
- 运行统计：done/blocked/tokens/calls/cache_hits/cache_by_tool。
- 后台运行状态：active 子进程。
- 交互 Shell / Git 只读/写工具接入。
- 写任务门禁、自动重试、严格输出、复核门禁。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 测试 9 PASS
- Super Agent E2E 8/8 PASS
- 审批 UI E2E 4/4 PASS
- 历史回放 E2E 3/3 PASS
- Agent 测试 91 PASS

## 回滚

- App 代码回退到 2.4.1 提交；静态缓存串回退 2.4.1。
