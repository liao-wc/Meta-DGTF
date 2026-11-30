# Meta-DGTF App V2.16.231

## 冷启动 health 误报

- local_autonomy 缓存未就绪时标记 _warming，health 不计 warning。
- 冷启动只保留 health_warming，缓存就绪后 warnings=[]。
