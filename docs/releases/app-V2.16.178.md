# Meta-DGTF App V2.16.178

## 新增（SA 专属）

- App 统一入口增加本地确定性只读探针：
  磁盘 / CPU内存 / 窗口 / 进程 / 运行时状态 等常见问题
  直接本地执行 executor_port，不进入 11 层审计，不走云端。

## 实测
```text
检查系统磁盘剩余空间：290ms done sa_core
检查当前 CPU 和内存使用情况：120ms done sa_core
列出当前可见窗口标题：107ms done sa_core
```

## 说明
```text
普通模式未改动；云端仍只在本地不可用/显式指定时兜底。
```