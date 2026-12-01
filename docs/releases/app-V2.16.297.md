# Meta-DGTF App V2.16.297

## 自工具稳定性

- win32_ops.practice 仅缓存成功结果；失败立即重试，不再冻结30分钟。
- 窗口枚举增加一次重试，降低 test window 竞态。
