# App V2.11.227 发布说明

日期：2026-11-14
主题：worker worktree 清理、local_run 隔离与静默 14 套全绿

## 修复

1. 磁盘耗尽
   - worker worktree 占用约 191GB；
   - 新增 cleanup_old_worktrees.py，只清理 worktree 副本；
   - D 盘 0.67GB → 35GB。

2. local_run 被 worktree 隔离配置拖垮
   - worktree 套件全局开启隔离且未恢复；
   - local_run 验收前显式关闭隔离。

3. 本地 job 被误清理
   - 移除“无 running 历史即清 job 键”的激进逻辑；
   - submit worker 增加阶段日志与异常兜底。

4. 本地状态被 idle 覆盖
   - history 未落盘时保持 queued/running。

## 验证

silent14 单分片静默窗口：

ok=true, passed=14, total=14, elapsed=279.5s

证据：

docs/acceptance_shards/latest.json

发布经 version_arbitrate 串行仲裁：2.11.226 → 2.11.227。
