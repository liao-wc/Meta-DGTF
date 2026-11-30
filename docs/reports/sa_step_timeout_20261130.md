# 自主 Mission 单步硬超时（2026-11-30）

## 实现
```text
autonomy_driver.start：
  state.step_timeout_s 保存（默认90s）。

_tick_one：
  用 daemon thread 执行 step_fn，
  join(timeout=step_timeout_s)；
  超时则返回失败结果“执行超时（Ns）已放弃本次返回”，
  不再无限等待通用规划。
```

## 实测
```text
构造 step_fn sleep 5s，step_timeout_s=1：
  ELAPSED=1.0s
  STATUS=blocked
  STOP=budget_steps_failed
  HISTORY note=执行超时（1s）已放弃本次返回
```

## 边界
```text
超时只放弃本次返回；外部动作可能已发生，
不会自动回滚；仍需审批/审计保护。
```

## 当前
```text
App：2.16.175
```