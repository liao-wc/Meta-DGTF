# App V2.15.71（2026-11-20）

## 会话超时/审计拦截修复
- 根因一：workspaces 累积 42 个 worktree、461 个临时交付目录，git/状态聚合被拖住。
- 根因二：含「执行」的解释型问题被路由到 agent_loop，读大量文件导致 300s 超时。
- 清理：42 worktree + 461 临时目录，只剩主 worktree。
- 新增 worktree 自动清理：超过 6h，每 10 分钟最多清 80 个。
- 新增解释型问题守卫：介绍/解释/说明/什么是/怎么理解 → chat；含修改/创建/删除/运行命令/交付等动作词仍走工具。

## 实机
- 对话框「介绍下你执行任务的流程」→ 886 字正常回答，无 timeout、无审计拦截。
- 证据：docs/reports/dialog_explain_fix_20261120.json / docs/ui_dialog_explain_fix.png

## 测试
- source_delivery tests 26 PASS（新增 explain guard / worktree cleanup）。