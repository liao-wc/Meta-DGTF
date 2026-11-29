# App SA 专属链路体验修复（Round 100，2026-11-30）

## 正确入口
```text
POST /api/super_agent/unified/run
  mode=auto async=true dispatch=true
  permission=danger-full-access
轮询 /api/super_agent/unified/status?run_id=
```

## 问题
```text
SA 问“当前本机 SA 在线状态，并给检查建议”，
self_kernel 先命中 host_profile，返回硬件盘点，答非所问。
```

## 修复
```text
self_kernel.answer_query 在 host_profile 前增加 runtime_status：
  读 autonomy daemon_heartbeat / guardian_heartbeat
  返回在线状态、心跳秒数、ticks、检查建议
  带 evidence 文件路径

不修改普通模式；仅 SA self_kernel 意图优先级。
```

## 实测
```text
App 2.16.166，POST /api/super_agent/unified/run：
status=done，backend=sa_core，plan=self_kernel
final=SA 在线状态：在线。
      autonomy daemon 心跳 22.1 秒前（ticks=96），
      guard 心跳 1.9 秒前（ticks=188）。
      建议检查：打开 App /api/health 看 warnings；
      或运行 python scripts/mcp_acceptance_suite.py。
耗时约 2s（提交即完成）。
```

## 提交
```text
dgtf_super_agent/src/self_kernel.py
docs/reports/app_sa_chain_status_20261130.md
```