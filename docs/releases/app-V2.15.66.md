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
## worktree 创建阶段取消（补充边界）
- worktree add 改为可取消子进程，取消后直接删半成品目录/分支。
- 实机：异步 job 取消仍约 51s 才返回，主要耗时在 git worktree 初始化阶段，kill 不能立即中断其子进程。
- 单测：源码交付测试子进程取消 PASS（22 tests）。
- 结论：取消在 worktree 初始化完成后才稳定生效；这是明确边界。
