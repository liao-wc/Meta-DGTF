# Meta-DGTF App V2.16.174

## 改进（SA 面板性能）

- `/api/sa/feedback` GET 增加 5s 只读缓存（按查询参数分区）：
  首次约 5.6s，二次约 20ms。
- `/api/autonomy/status` 在 App 启动后后台预热 5s 缓存：
  首次打开面板不再走 3.7s 冷路径。

## 说明
```text
只读快照缓存；写操作/不同查询参数不共享缓存。
普通模式未改动。
```