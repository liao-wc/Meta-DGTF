# App V2.11.233 发布说明

日期：2026-11-15
主题：worktree隔离准备等待120s

## 修复

- isolation prepare join 45s → 120s；
- 重负载下 git worktree add/session/create 可能 >45s，
  原逻辑误判 prepare_timeout，导致 worktree patch_missing。
- fail-closed 语义不变：120s 仍未完成才判失败。

## 验证

- worktree 专项 PASS；
- App /api/ping 2.11.233。

版本号 2.11.232 → 2.11.233。
