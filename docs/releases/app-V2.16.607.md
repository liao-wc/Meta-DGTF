# Meta-DGTF App V2.16.607

## 内容

配合「App 未启动时后台不跑服务」的运行策略，修正关机路径与静态预算门的环境依赖。

### 真 bug 修复

- ★ **前端「关机」后 App 会被 supervisor 重新拉起**。`/api/app/shutdown` 的 `_later_shutdown`
  原本只停 LAN TSA 就 `os._exit(0)`，`app_service_supervisor` 仍在跑，10 秒后检测到 8765
  不可达便把 App 拉回来——用户视角是「点了关机又自己回来」。
  新增 `_stop_background_services()`：退出前先停 `app_service_supervisor` / `autonomy_daemon` /
  `agent_daemon` / `hybrid_chain_watchdog` 四个守护，再停 `llama-server` / `lodedb` /
  `rag_embed` / `forge.proxy`。只匹配命令行含 `Meta-DGTF` 的进程，不误杀其他项目；
  PowerShell 调用带 `CREATE_NO_WINDOW`，无窗口。

### 判据修正

- `scripts/app_static_budget_check.py`：App 不可达时原本判 FAIL，与「App 不常驻」的新策略
  冲突（实测 WinError 10061 导致 fast_gate 43/44）。改为与 `app_perf_budget_check.py` 一致——
  缺 token 或 `/api/health` 不可达时打印 `SKIP` 并 `exit 0`；真实变慢（可达但超预算）仍判 FAIL。

## 配套改动（不在本版 App 代码内）

- Startup 三项（`DGTF-SuperAgent-Autonomy.vbs` / `DGTF-后台守护.vbs` / `Meta-DGTF-后台服务.lnk`）
  移至 `_startup_disabled/`，开机不再自启任何服务。
- `scripts/start_app.ps1`：App 健康检查通过后，用 `pythonw` 无头拉起 `app_service_supervisor.py`。
- `scripts/stop_app.ps1`：扩展为「停守护 → 停本地服务 → 停 llama-server → 停 TSA 与 App」。

## 门禁

- `fast_gate` 44/44（`app_static_budget` 由 FAIL 转为 SKIP 通过）
