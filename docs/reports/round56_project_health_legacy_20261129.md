# project_health legacy 误报修复（Round 56，2026-11-29）

## 问题
```text
guard 的 project anomalies 仍包含：
  local_chain_degraded / local_llm_down / llm_shim_down
这是 legacy 0.5B 链退役后的旧判据，
与 sensors 的 by_design 抑制不一致。
```

## 修复
```text
sensors.app 增加：
  local_autonomy_by_design
  hybrid_ready

project_health：
  若 local_autonomy_by_design 或 hybrid_ready 为真：
  不再报 local_chain_degraded / local_llm_down / llm_shim_down；
  其他真实异常仍保留。
```

## 验证
```text
live project snapshot：
  app.ok=true，local_autonomy_by_design=true，hybrid_ready=true
  anomalies：app_flapping，evidence_stale ×3
  legacy 三项已消失

guard 重启后 guardian_heartbeat：
  project_anomalies：app_flapping，evidence_stale ×3
  auto_daemon：pid=23840，stale=false
```

## 说明
```text
app_flapping 来自本轮多次重启 App 的 1 小时窗口，会自然衰减；
evidence_stale 是旧报告时间戳，不影响核心能力。
```