# App V2.16.632

## 修复：验收模式绕过 watchdog 启动开关（残留进程根因）

上一版（2.16.631）修了 `agent_daemon` 绕过 `--no-agent-daemon`，但门禁跑完仍残留
`hybrid_chain_watchdog`，把 8080/8081/11434/8774 全拉起来。

### 定位手法

在 `hybrid_chain_watchdog.py` 启动时临时注入一行父进程命令行日志（抓到后已移除，
文件字节级恢复原样），下一轮门禁直接抓到：

```
DIAG parent_pid=10604 name=python.exe cmd=...server.py --port 51493 --http
  --no-agent-daemon --local-chain-watchdog off --token ...
```

父进程就是 `app_startup_budget_check.py` 起的**临时 server**——它明明传了两个 off 开关。

### 根因

`server.py` main() 里 `hybrid_chain_supervisor.start_thread()` 那段是**无条件**的：
既不检查 `args.no_agent_daemon`，也不检查 `--local-chain-watchdog off`（即 `_local_chain_mode()`）。

它内部起守护线程 → `ensure()` → `subprocess.Popen(hybrid_chain_watchdog.py --interval 20)`。
临时 server 被 terminate 后留下独立 watchdog 孤儿进程。

与 2.16.631 修的 agent_daemon 是**同一类 bug**：验收/测试开关在部分启动路径上没被尊重。

### 修法

与另外两处守护启动对齐：

```python
if args.no_agent_daemon or _local_chain_mode() == "off":
    print("  Meta-DGTF 混合链守护：验收/测试模式跳过（避免残留进程）")
else:
    _wb_start = _wbs.start_thread()
    ...
```

### 验证

| | 修前 | 修后 |
|---|---|---|
| 门禁后残留守护 | 2（agent_daemon + watchdog）→ 1 | **0** |
| 监听端口 | 8080/8081/11434/8774 被拉起 | **全 free** |

`fast_gate` 56/56。两处守护启动现在都尊重验收开关。
