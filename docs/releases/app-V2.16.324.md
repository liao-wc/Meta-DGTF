# Meta-DGTF App V2.16.324

## 快路判定修复

- 修复异步层调用不存在的 can_local_task 导致快路任务仍走 12s DSH bind。
- 本地读文件/python print/allowlist git 任务提交即跳过 bind。
