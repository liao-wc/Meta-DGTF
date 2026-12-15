# App V2.16.640

## 修复：App 重启后 `agent_daemon` 被误判「复用外部实例」而缺失

### 怎么发现的

2026-12-16 01:42 与 03:16 两次用 `start_app.ps1 -Restart` 重启后，`ops_status` 都报
`FAIL 核心进程 缺失: agent_daemon`，`/api/health` 出现 `warnings: ['agent_daemon']`；
启动日志写着：

```
Agent 常驻：运行中（pid=复用）
Agent 守护：复用已运行实例（pid 外部实例，轮询 60s，知识刷新 关）
```

第一次靠手动 `POST /api/agent/autopilot {"enabled": true}` 才拉起；第二次重启后再次复现。

### 根因

`agent_daemon_status()` 为兼容「没有 pid 文件的历史实例」有一条推断：

```python
recent = (not stop_pending and not explicitly_stopped and _app_ap_on
          and age is not None and age < 150)
running = bool(managed or pid or recent)
```

`start_app.ps1 -Restart` 会先把旧的 `agent_daemon.py` 进程停掉，但它的日志刚写过
（年龄 <150s）。新 App 启动调用 `start_agent_daemon()` 时看到 `running=True`
（毫无 managed / pid 支撑，只是 `recent`），于是直接「复用」，不再拉起新进程；
等日志变旧后也没人再检查，守护就此缺失。

### 修法

`start_agent_daemon()` 只在两种情况下认定「已在运行」：

1. 确定信号：`managed`（本进程拉起的 Popen 存活）或 `pid` 文件指向的进程存活；
2. 仅 `recent` 日志推断出来的：再查一次真实进程表（PowerShell CIM 匹配命令行含
   `agent_daemon.py` 且含 `Meta-DGTF` 的 python 进程）。查到才复用；查不到就正常拉起。

若进程表探测本身失败（返回 None），保守沿用旧行为（宁可不重复起）。

### 验证

- 重启 App 后：启动日志应出现 `Agent 常驻：运行中（pid=<新pid>）`，`ops_status` 核心进程
  全部在跑，`/api/health` warnings 为空；`dgtf_memory/agent_daemon.app.pid` 与真实进程一致；
- 若已有真实外部 `agent_daemon.py` 在跑，仍走复用（不重复拉起）。

### 影响面 / 回滚

- 只改 `dgtf_app/server.py`（新增 `_agent_daemon_proc_present()` 与 `start_agent_daemon()`
  的复用判定）；仅在首次启动/复用分支实际执行一次 PowerShell 查询（~1s）。
- 回滚：还原该两处改动并回退 `APP_VERSION` / 缓存串 / 相关文档版本号。
