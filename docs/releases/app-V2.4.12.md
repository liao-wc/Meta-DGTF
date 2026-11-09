# App 2.4.12（2026-11-10，PATCH · Super Agent 定时任务）

## 主题

Super Agent 定时任务：App 内新增/查看/删除，后台每 5s 检查，dry 默认只读执行。

## 改动

- dgtf_app/agent_scheduler.py：JSON 存储 + 后台 daemon + 子进程 runner。
- GET/POST /api/agent/schedules；POST /api/agent/schedules/delete。
- App 配置区「定时」入口。
- 间隔最小 60s；默认 dry / read-only；输出写 dgtf_memory/agent_schedule_runs。

## 验证

- 定时 API：add/list/delete PASS
- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 删除 agent_scheduler.py 与路由/按钮；缓存串回退 2.4.11。
