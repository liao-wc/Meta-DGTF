# App V2.11.104 发布说明

日期：2026-11-13
主题：全部本地任务 worktree 隔离与合并/清理策略

## 改动

- 新增 Worker 隔离配置：
  - enabled=true
  - mode=worktree
  - merge_mode=patch
  - cleanup=true
- 每个本地 Ticket：
  - 创建独立 git worktree：
    dgtf_memory/super_agent_workers/<ticket>/worktree
  - 创建 cwd=worktree 的独立 DSH 会话；
  - prompt 注入 worktree 约定和最近对话上下文；
  - 执行结束采集 staged diff 为 changes.patch；
  - 可选 commit（--no-verify）；
  - cleanup 时删除 worktree 并 prune；
  - 保留 worker_dir 下 changes.patch / merge.json / isolation.json。
- 合并策略：
  - patch：默认不修改主工作树；
  - apply：仅主工作树 clean 时自动 git apply，否则保留 patch；
  - POST /api/super_agent/worker_isolation/apply 手动应用 patch。
- 新增 API：
  - GET/POST /api/super_agent/worker_isolation
  - POST /api/super_agent/worker_isolation/apply
- 新增验收：
  - scripts/super_agent_worktree_check.py
  - 全量验收从 8 套扩展为 9 套。
- 版本号 2.11.103 → 2.11.104，缓存标记 2.11.104-worktree-isolation。

## 验证结果

worktree 验收：

- 本地任务在 worktree 中执行；
- 写入文件后 changes.patch 生成（226 bytes）；
- worktree 已清理；
- 主工作树未被修改；
- apply 后主工作树出现测试文件，测试后清理；
- 全量验收 9/9 PASS。

## 注意

- worktree 从 HEAD 创建，不包含主工作树未提交改动。
- DSH 每 Ticket 会话结束后已 cancel，但删除 API 未打通，会话保留在 DSH GUI 供审计。
