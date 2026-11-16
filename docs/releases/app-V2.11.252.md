# App V2.11.252 发布说明

日期：2026-11-16
主题：DSH 改为按需拉起（不再自动复活）

## 现象

DSH（DeepSeek Harness）被关掉后约 30 秒内自行回来；冷启动机器后也会跟着 App 出现。

## 根因

- `_dsh_port_watchdog`（`dgtf_app/server.py:2929`）每 30 秒调
  `_ensure_dsh_web_base(auto_start=True)`；探测不到 DSH RPC 且 `_dsh_gui_running()`
  为假时直接 Popen `DeepSeek Harness.exe`（2898-2914）。
- 实测该实例父进程即 App 的 `pythonw -u dgtf_app/server.py --port 8765`，
  与 Windows 自启无关：注册表 Run、启动文件夹、计划任务中均无 DSH 项
  （`DSHUpdate0.2.2rc2` 处于 Disabled）。
- 另两条拉起路径：提交失败 kick（`_dsh_kick_autostart`，仅 `/api/dsh/current` 触发）、
  Super Agent 自愈/恢复（`_super_agent_unified_heal` 等，仅 HTTP 接口触发）。

## 修改

- `DGTF_DSH_PORT_WATCH` 默认值 `"1"` → `"0"`，端口守护线程默认不启动；
- 启动日志区分「已启动」/「关闭（按需拉起）」，不再默认静默开启；
- `DGTF_DSH_AUTO_START` 与提交失败 kick 保持不变：用户在 App 内提交或点击 DSH 动作时仍按需拉起；
- 后台线程（DSH 守护巡检走 `_dsh_current_prompt`、闭环队列 worker）不调用
  `_ensure_dsh_web_base`，因此不会唤醒已关闭的 DSH。

## 行为差异

| 场景 | 2.11.251 | 2.11.252 |
|---|---|---|
| 关掉 DSH 窗口 | 30 秒内被拉回 | 保持关闭 |
| App 内提交 DSH 任务 | 直接提交 | 先按需拉起再提交 |
| 冷启动机器 | App 起后 DSH 随后自动起 | 只在用到 DSH 时才起 |
| 新端口发现 | 守护 30 秒内写回 `dsh_web_url.txt` | 首次 DSH 请求时按需探测 |

## 回退

`setx DGTF_DSH_PORT_WATCH 1`（或启动前 `$env:DGTF_DSH_PORT_WATCH="1"`）后重启 App。

## 验证

- `python -m py_compile dgtf_app/server.py` 通过；
- `scripts/file_integrity_check.py` bad=0；
- `scripts/app_version_check.py` 通过；
- `fast_gate.py`（系统 Python）全绿；
- 行为判据：重启 App 后关掉 DSH，30 秒内不再被拉起；在 App 内提交任务时按需拉起。
