# daemon + App soak 并行 10 分钟（2026-11-29）

## 场景

```text
同时运行：
1. 真实 autonomy daemon：
   --forever --interval 15
2. App soak：
   self_soak.py --minutes 10 --interval 15
```

## 结果

```text
ok：true
samples：32
errors：0
failed_delta：0
max_active：1
audit：ok，6807 行，broken=[]
storage_ok：true
```

## 意义
```text
daemon 与 App 两套调度器并行时：
tick 锁 + GoalStore 锁仍让目标只由单一执行者推进，
没有重复尝试/审计断链。
```

## 清理
```text
测试 daemon 已停止；STOP marker 已移除；
guard-only 守护保持运行。
```