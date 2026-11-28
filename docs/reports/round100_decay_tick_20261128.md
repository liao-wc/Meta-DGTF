# Round 100：decay 预算 + 静默 tick 失败修复（2026-11-28）

## window100 + decay0.9 预算

```text
memory.decay_planner_arms
loop 优先使用 decay 统计
输出 stats_decay
```

真实目标读数：

```text
云成本：cloud_avg_tokens=1102，est_latency_ms=1584
（decay 策略由此前分析 1099/1591 一致）
```

## 发现的真实问题

```text
loop.py 一处括号语法错误
App 的 _run_once_bg 把异常静默吞掉
→ 目标长时间 pending，tick 不执行
```

## 修复

```text
修正 loop.py 语法
_log_bg_error：run_once/run_loop/watchdog 后台异常写入
  dgtf_memory/autonomy/bg_errors.log
```

## 回归

resilience 67/0；tick 真实执行并完成目标。