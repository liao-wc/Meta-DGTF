# App V2.11.173 发布说明

日期：2026-11-14
主题：全量 25 套五项失败全部修复

## 修复

1. worktree
   - 探针文件名加时间戳，避免并发测试互撞；
   - isolation.main_untouched / apply 专项 PASS。

2. team_aggregation
   - 子会话结果记录负责角度；
   - 综合答案缺失角度时，按角度追加对应子答案；
   - 三角度覆盖专项 PASS。

3. ui_contract
   - /api/super_agent/dsh_jobs 异步缓存；
   - warming 返回 scanned / max_wall_s / session_source 等完整字段；
   - /api/super_agent/unified/status 跳过同步 reconcile，改后台线程；
   - ui_contract 专项 PASS。

4. runtime
   - health 快路径返回真实 worker 目录数；
   - runtime 专项 PASS。

5. local_run
   - 专项 PASS：137.4s，outbox sent，多任务隔离 PASS。

## 验证

五项专项：

worktree          PASS
team_aggregation  PASS
ui_contract       PASS
runtime           PASS
local_run         PASS

此前全量 25 套其余 20 项均 PASS，因此进入 25/25 复跑。

版本号 2.11.172 → 2.11.173，缓存标记 2.11.173-full-fixes。
