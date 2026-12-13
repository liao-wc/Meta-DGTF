# App V2.16.631

## 修复：`--no-agent-daemon` 被 autopilot 分支绕过

`dgtf_app/server.py` 的 main() 里有两处启动 `agent_daemon`：

1. 行 35387 附近：`if not args.no_agent_daemon:` —— 正确遵守 CLI 开关
2. 行 35256 附近：`if _autopilot_cfg_load().get("enabled", True):` —— **只看配置开关，完全不检查 `args.no_agent_daemon`**

autopilot 配置默认 `enabled=True`，所以第二处**无条件**启动 agent_daemon。
后果：验收/测试模式传了 `--no-agent-daemon` 仍然会拉起它；临时 server 被
terminate 后留下 agent_daemon 孤儿进程。

实测证据：
- `fast_gate` 跑完后残留 **2 个守护**（`agent_daemon` + `hybrid_chain_watchdog`）
- 单独跑 `app_startup_budget_check.py`（它传了 `--no-agent-daemon`）不残留 agent_daemon
- 修复后重跑门禁：守护从 2 个降到 1 个 —— agent_daemon 不再残留

修法：第二处加上 `not args.no_agent_daemon and`，与 CLI 开关语义对齐。

## 未定位的残留（诚实记录）

门禁跑完后仍有 `hybrid_chain_watchdog` 单独残留（起 8080/8081/11434/8774）。
二分定位到 fast_gate 并行段的 14 项静态判据范围（`context_layers` …
`llm_credentials`），但逐个检查这些脚本都没有启动进程的路径
（唯一命中 `subprocess.Popen` 字样的 `tests_no_console_window.py` 是纯 tokenize 静态扫描）。

不影响 56/56 判据正确性；用 `scripts\stop_app.ps1` 可随时收尾。待后续专项排查。

## 判据

- `fast_gate`：56/56（更新完整性基线后）
- agent_daemon 残留：修复前后 2 → 1（已消除该类残留）
