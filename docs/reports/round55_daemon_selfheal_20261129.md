# 自主 daemon 掉线自愈 + 心跳归属修复（Round 55，2026-11-29）

## 自愈验证
```text
kill 原 forever daemon（PID 24248）；
guard-only 下一轮检测到心跳过期/进程不存在；
自动拉起新 forever daemon：PID 23840；
daemon_heartbeat：pid=23840，ticks=2，idle。
```

## 心跳归属修复
```text
旧问题：forever daemon 也调用 _write_heartbeat 覆盖 guardian_heartbeat；
导致 supervisor 误把自主 daemon 当 guardian。
修复：forever 只写 daemon_heartbeat.json；
guardian_heartbeat 由 guard-only 独占。

修复后：
  guardian_heartbeat：pid=4160，mode=guard_only
  daemon_heartbeat：pid=23840，state=idle
```

## 仍待处理
```text
guard 的 project anomalies 仍包含：
  local_chain_degraded / local_llm_down / llm_shim_down
这是 legacy 0.5B 链退役后的旧判据；
下一轮把 by_design 抑制扩展到 project_health。
```