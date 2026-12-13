# App V2.16.637

## 修复：混合链守护启动门禁把「hybrid 默认 off」误判成验收/测试模式

### 怎么发现的

用户反馈侧栏「本地 LLM」状态灯变灰。核对：

- `/api/health → hybrid_chain` 三条通道全红：llama(8080) `WinError 10061` 拒绝连接、
  forge(8081) 不可用、ollama(11434) 超时；8774 LodeDB 也一并掉线；
- 但 `hybrid_chain_watchdog.log` 在 12-13 23:13:54 之后再无记录，
  `hybrid_chain_supervisor.log` 最后一次「thread started」停在 **12-13 23:13:42**。

### 根因（已实测复现）

2.16.632（commit `62b339d9`，12-13 23:23）为修「验收/测试模式的临时 server 拉起
watchdog 留下孤儿」，把混合链守护启动条件改成：

```python
if args.no_agent_daemon or _local_chain_mode() == "off":
    # 跳过 watchdog 自愈线程
```

但 `_local_chain_mode()` 在 **hybrid 部署下的正常默认值就是 `"off"`**
（`local_chain.resolve_mode(None)`：hybrid 模式下 8772/8773 旧 0.5B 本地链已退役）。
于是正常 App 也被当成「验收/测试模式」跳过守护 ⇒ watchdog 被 fast_gate 清理后
无人再拉起 8080/8081/11434/8774 ⇒ 本地 LLM 灯灰。

### 修法

混合链守护与旧 0.5B 本地链开关无关，只按验收/测试模式跳过：

```python
if args.no_agent_daemon:
    print("  Meta-DGTF 混合链守护：验收/测试模式跳过（避免残留进程）")
else:
    _wb_start = _wbs.start_thread()
```

### 验证

- 修复后重启 App：`hybrid_chain_supervisor.log` 出现新的
  `thread started ...` / `spawned watchdog pid=…`；
- `hybrid_chain_watchdog_state.json` 恢复每 20s 更新；
- `/api/health → hybrid_chain`：llama/forge/ollama 全部 `ok=true`（15.9 / 39.5 / 81.5ms）；
- 无头浏览器核查侧栏：`本地 LLM` 灯由 `dot no`（灰）恢复 `dot ok`（绿）；
- 验收/测试模式（`--no-agent-daemon`）仍然跳过，不再产生孤儿 watchdog。

### 影响面 / 回滚

- 只影响 App 启动时是否拉起混合链 watchdog，不改变推理链路与数据；
- 回退：`python scripts/safe_file_ops.py restore --backup <app_release 快照目录>`。
