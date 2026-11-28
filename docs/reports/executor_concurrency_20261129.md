# 并发执行器 + tick 互斥（2026-11-29）

## 问题

```text
6 个 run_once 同时触发时，多个 AutonomyLoop.tick 并行执行
→ 目标重复尝试/active 卡住/脚本超时
```

## 修复

```text
AutonomyLoop.tick 外层加 _tick_guard：
  dgtf_memory/autonomy/.tick.lock（msvcrt 非阻塞锁）
  拿不到锁直接返回 {ok:false, skipped:tick_busy}
```

## 验证

```text
autonomy tick guard exclusive PASS
autonomy tick guard reacquire PASS
BACKEND RESILIENCE PASS 73 / 0

并发执行：3/3 done，attempts 1
health ok=true，warnings=[]
```