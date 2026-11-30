# 通用状态 Mission：status_probe（Round 202，2026-11-30）

## 问题
```text
无 template/actions 的通用目标：
  “检查本机 SA 运行状态并报告”
  此前会落入通用 LLM 规划，可能 50s+。
```

## 修复
```text
executor_port 新增只读动作 status_probe：
  读 autonomy/daemon_heartbeat.json
  读 autonomy/guardian_heartbeat.json
  输出心跳 age/ticks；
  加入 READ_ONLY_OPS，read-only 可执行。

autonomy_driver._inline_readonly_actions：
  目标含 运行状态/在线状态/健康/daemon/守护/系统状态 时，
  自动生成 status_probe，不再走通用 LLM 规划。
```

## 实测
```text
真实 mission：goal=检查本机 SA 运行状态并报告
  无 template/actions
  12.3s
  status=done，steps_done=1
  stop_reason=budget_steps，last_note=actions:ok

last_output：
  SA 状态：autonomy daemon 心跳 5.8 秒前（ticks=822），
  guard 心跳 5.8 秒前（ticks=1434）
```

## 测试
```text
test_executor_permission：6 passed
新增 status_probe 只读允许 + 输出心跳断言。
```

## 当前
```text
App：2.16.175
warnings：[]
```