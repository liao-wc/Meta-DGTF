# 底层原理深读：worktree

- 文件：dgtf_super_agent/src/autonomy/worktree.py
- 行数：238
- 角色：隔离工作区：git worktree 创建/清理/合并；主工作区脏时拒绝合并

## 关键符号

- class WorktreeManager：
  - __init__()
  - create()
  - head()
  - status()
  - commit()
  - discard()
  - list()
  - merge()
- def _run(root, args, timeout)
- def _run_cancellable(root, args, timeout, cancel_path)：git 子进程：轮询 cancel 标记，命中立即 kill。
- def _cleanup_stale_worktrees(root, ttl_s, max_remove)：清理超过 TTL 的源码交付/池 worktree 临时目录，防止 git 元数据膨胀。

## 调用关系

- _run → Path, Popen, _cleanup_stale_worktrees, _run, _run_cancellable, append, bool, chr, communicate, exists
- _run_cancellable → Path, Popen, _cleanup_stale_worktrees, _run, _run_cancellable, append, bool, chr, communicate, exists
- _cleanup_stale_worktrees → Path, Popen, _cleanup_stale_worktrees, _run, _run_cancellable, append, bool, chr, communicate, exists
- WorktreeManager → Path, Popen, _cleanup_stale_worktrees, _run, _run_cancellable, append, bool, chr, communicate, exists

## 状态与 IO

- dgtf_memory/",
- 读写信号：Path(、Popen、subprocess

## 安全/恢复点

- cancel
- rollback
- stale
- verif

## 不变量

- 主工作区 dirty 时拒绝 merge
- 合并失败 abort
- 临时分支/worktree 必须清理

## 深读问题

- 这个模块的核心类/对象是什么？
- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。