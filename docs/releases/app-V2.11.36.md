# App V2.11.36 发布说明

日期：2026-11-13
主题：单实例护栏 + App 守护指数退避 + 验收单飞锁等待

## 改动

- **单实例护栏**（`dgtf_app/server.py`）：启动时在任何副作用（回填中断任务、启动守护、恢复队列）之前先探测端口；已被占用则打印原因并以退出码 2 退出，避免重复启动把在途任务误标 `interrupted`。
- **App 守护指数退避**（`scripts/app_service_supervisor.py`）：新增 `dgtf_memory/app_supervisor_state.json` 记录连续失败次数与下次重试时间；启动 12s 内不健康按 15s→30s→60s→…→600s 退避，恢复健康清零；端口被占用时继续拒绝再拉实例，杜绝重启风暴。
- **验收单飞锁改为等待**（`scripts/run_super_agent_acceptance.py`、`scripts/super_agent_acceptance_matrix.py`）：`wait_s` 由 0 改为 300，并发验收排队执行而非互相跳过。
- 版本号 2.11.35 → 2.11.36，静态资源缓存标记 20261113a。

## 验证

- 重复启动：已有实例运行时再次启动 → `dup_exit=2`，输出“Meta-DGTF 已在运行：端口 8765 已被占用……本次启动退出，不影响现有实例”，原实例 PID 保持不变，无中断任务等副作用。
- 守护健康路径：`app_service_supervisor.py --once` → `{"ok": true, "action": "none", "reason": "healthy"}`。
- 退避逻辑单测（隔离临时状态文件）：退避窗口内 `{"reason": "backoff", "fails": 1, "next_try_in_s": 59}`；启动后不健康 12s 收口 `started_unhealthy`，`fails=1`、`backoff_s=15` 并落盘。
- 隔离验收矩阵（含团队并行）：11/11 PASS，`runs/super_agent_acceptance/20261113_004134/report.json`。
- 统一验收套件：10/10 PASS，`docs/super_agent_acceptance_latest.json`。
