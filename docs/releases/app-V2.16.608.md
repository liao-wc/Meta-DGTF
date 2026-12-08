# Meta-DGTF App V2.16.608

## 内容

动态验证 V2.16.607 的关机链路时发现的两处缺陷。

### 真 bug 修复

- ★ **`hybrid_chain_watchdog` 在受限 Job 环境下无法拉起任何服务**。
  其 spawn 固定带 `CREATE_BREAKAWAY_FROM_JOB`（0x01000000）且**无 fallback**，
  进程被放进禁 breakaway 的 Job 时抛 `PermissionError: [WinError 5] 拒绝访问`，
  日志表现为 `spawn_failed` 全红、llama-server / lodedb / forge 一个都起不来。
  改为与 `app_service_supervisor._start_app` 同口径：先试 breakaway，失败则退化为
  `CREATE_NO_WINDOW | DETACHED_PROCESS` 启动。注入的 `spawn_fn` 保持两参数签名
  （`test_hybrid_chain_watchdog.py` 依赖），fallback 只作用于默认实现。

- ★ **关机不停 ollama**。`_stop_background_services` 的 PowerShell 只匹配
  `python.exe` / `pythonw.exe` / `llama-server.exe`，而 watchdog 的 `ollama_11434`
  目标是 `tools/ollama/ollama.exe`，关机后 11434 仍在监听。补入 `Name='ollama.exe'`。

### 配套（scripts，不在 App 代码内）

- `scripts/start_app.ps1`：App 健康检查后除 `app_service_supervisor` 外，再用
  `pythonw` 无头拉起 `hybrid_chain_watchdog.py --interval 20`，保证本地模型链路
  随 App 起、不随开机起。

## 门禁

- `fast_gate` 44/44
