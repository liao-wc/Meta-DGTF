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

## worktree sparse-checkout 优化（补充）
- worktree 创建改为 --no-checkout + sparse-checkout：只取 dgtf_super_agent/scripts/docs/dgtf_app/dgtf_engine。
- 实测创建：9.0s（原 30-120s），5291 个文件。
- 异步交付：16.4s done；交付内 unittest 通过。
- 异步取消：12.0s canceled（原 51s）。
- 小仓库/测试仓库 sparse 失败自动回退普通 worktree。
- 证据：docs/reports/source_delivery_sparse_20261120.json、source_delivery_async_cancel_20261120.json

## 16 短 + 4 长混合并发（补充）
- 16 个短任务（5 test + 1 write）全部 6/6 done。
- 4 个长任务（20 test）全部 20/20 done。
- 3 个异步源码交付全部 done。
- 总耗时 533.6s；期间 long/tasks 45 次采样 mean 0.024s / max 0.045s。
- 证据：docs/reports/mixed_16_4_concurrency_20261120.json
