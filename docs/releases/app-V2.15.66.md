# App V2.15.66（2026-11-20）

## 源码交付取消链路
- source_delivery 测试命令改为可取消子进程，轮询 cancel 标记后 kill。
- 取消时不 commit，直接失败回滚 worktree/分支。
- 新增 POST /api/super_agent/source/delivery/cancel {job_id}。
- 异步 job 状态支持 canceled。
- 实机：sdjob-dd5d30dc00f8 取消成功，status=canceled。
- 边界：取消仍要等待 worktree 初始化完成，本次 26s 到结果。

## 验证
- source_delivery cancel tests 22 PASS
- async job cancel PASS