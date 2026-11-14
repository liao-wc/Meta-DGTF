# App V2.11.226 发布说明

日期：2026-11-14
主题：本地任务固定独立 DSH 会话

## 问题

本地任务在 DSH 建会话超时后会回退主会话，导致主会话 goal/上下文污染：

- local_run 返回“本地验收未通过”总结而非执行任务；
- worktree 隔离偶发未生效（patch_missing、probe 留在主工作区）。

## 修复

- 本地对话绑定 allow_main=False；
- 建会话失败不再回退主会话；
- session/create 重试 2 次，timeout 30s；
- full-access timeout 15s。

## 验证

py_compile PASS；worktree/local_run 专项待复测。
发布经 version_arbitrate 串行仲裁：2.11.225 → 2.11.226。
