# SA 自主 daemon 连续运行观察（2026-11-29）

## 方式

```text
受管理后台作业运行：
python -u scripts/autonomy_daemon.py --forever --interval 15 --root .
不调用任何 run_once。
```

## 观察

```text
sample 1（约 90s）：
  pid=26340，ticks=7，state=tick
sample 2（约 3min）：
  pid=26340，ticks=12，state=tick

进程稳定、心跳持续递增，没有崩溃。
```

## 清理

```text
观察结束后终止作业；
移除 STOP marker；
guard-only 守护保持运行。
```

## 意义
```text
SA 的自主循环不是一次性演示：
常驻 daemon 以 15s 间隔持续调度，
目标/守护/状态都真实推进。
```