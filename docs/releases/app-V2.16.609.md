# Meta-DGTF App V2.16.609

## 内容

关机停服范围补全 + 启动入口全无头化。

### 真 bug 修复

- ★ **关机后残留 8772 与 llama 启动器**。`_stop_background_services` 的模式表只覆盖
  supervisor / autonomy / agent / watchdog / lodedb / rag_embed / forge，
  漏了 `dgtf_local_llm/service.py`（8772 本地推理）与 llama 的启动器
  `start_wackmall.py` / `start_llama_server.py`。实测关机 40s 后仍有 1 个无法归类的
  Python 进程存活。补入三项。

### 配套（scripts，不在 App 代码内）

- `scripts/start_local_services.ps1`：服务解释器由 `python.exe` 改为 `pythonw.exe`
  （GUI 子系统、不分配控制台），环境校验仍用 `python.exe`。
- `scripts/setup_isolated_service.ps1`：生成的服务启动命令由 `-NoNewWindow` 改为
  `-WindowStyle Hidden`（前者共享当前控制台，从 GUI 拉起时不可控）。
- `scripts/start_app.ps1`：除 supervisor 外再拉起 `hybrid_chain_watchdog`（见 2.16.608）。

### 无头化覆盖清单（本轮核对结果）

| 入口 | 方式 |
|---|---|
| server.py 8765 | `pythonw` + `-WindowStyle Hidden` |
| app_service_supervisor | `pythonw` + Hidden；内部 spawn 带 `CREATE_NO_WINDOW` |
| hybrid_chain_watchdog | `pythonw` + Hidden；内部 spawn 带 `CREATE_NO_WINDOW + DETACHED`（含 breakaway fallback） |
| start_local_services（rag_embed / 8772） | `pythonw` + Hidden + 重定向 |
| setup_isolated_service（server.py） | `-WindowStyle Hidden` |
| run_scheduled_e2e（powershell） | `-WindowStyle Hidden` |
| server.py 内 8 处 Popen | 全部带 `creationflags` |
| 浏览器 / DeepSeek Harness | 保留窗口（GUI，必须可见） |

## 门禁

- `fast_gate` 44/44
