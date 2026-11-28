# GoalStore 跨进程并发压测（2026-11-29）

## 场景

```text
4 个独立进程，各写 25 个目标到同一 goals.json
总目标数：100
```

## 结果

```text
ok：true
rows：100
expected：100
missing：[]
extra：[]
stderr：[]
```

## 意义

```text
finish/add/start/retry/next_ready 全部跨进程锁之后，
并发写不再丢目标；
100 个唯一目标全部落盘。
```