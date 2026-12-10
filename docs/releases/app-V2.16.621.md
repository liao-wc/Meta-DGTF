# Meta-DGTF App V2.16.621

## 内容

修「又弹命令窗口」。这是用户直接报告的体验问题。

### 根因

`scripts/_subproc_safe.py` 的 `run_safe()` 用 `subprocess.Popen` 启动门禁子进程，
但**没有设 `creationflags=CREATE_NO_WINDOW`**。Windows 上每启动一个子进程就分配
一个控制台窗口，跑一次门禁弹几十次黑窗。

同样的遗漏还有一处：`dgtf_app/agent_scheduler.py:182` 启动 autonomous_runner
子进程时也没设标志，那是 App 侧的弹窗来源。

其余 App 侧启动点（`hybrid_chain_supervisor` / `local_chain` / `launcher` /
`tsa_autostart`）经核对**都已有** `creationflags`，不是问题。

### 修复

- `scripts/_subproc_safe.py`：`_NOWIN = CREATE_NO_WINDOW`（仅 win32，其他平台为 0），
  应用到 Popen 与 taskkill 两处调用
- `dgtf_app/agent_scheduler.py`：autonomous_runner 的 Popen 加同标志

### 判据（`scripts/tests_no_console_window.py`，5 项）

不靠 grep 源码，而是**实测**：起一个子进程调 `GetConsoleWindow()`，
返回 0 才说明没有独立控制台。另加静态检查防止以后改回裸 Popen。

实测结果：`GetConsoleWindow=0`，确认无窗口。

### 判据变化

- `fast_gate` 54 → **55 项**（新增 `no_console_window`）

### 门禁

- `fast_gate` **55 / 55**
