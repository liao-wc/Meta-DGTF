# Meta-DGTF App V2.16.227

## coverage 冷启动

- 首次请求立即返回 warming，后台构建覆盖矩阵。
- 后续 30 秒缓存 + SWR；不再阻塞 32 秒。
