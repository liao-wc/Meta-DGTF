# App V2.11.230 发布说明

日期：2026-11-15
主题：worktree隔离超时修复与并发会话隔离

## 修复

1. isolation prepare 等待超时 15s → 45s，避免 worktree 创建慢被误判为失败。
2. worktree 验收使用独立 local_session_id，避免主会话/并发 run 串扰。
3. acceptance_cycle 在 FAST GATE 前预同步 README/snapshot 数字，
   避免文档漂移制造无效失败。

## 验证

- worktree 专项：全部 PASS；
- 完整循环：FAST GATE 32/32、silent14 14/14、门控回归 PASS；
- worktree 套件 43.1s；
- local_run 出现一次重试，仍是循环耗时主因。

版本号 2.11.229 → 2.11.230。
