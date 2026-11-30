# Meta-DGTF App V2.16.226

## coverage SWR

- /api/sa/links/coverage 增加 30 秒缓存。
- 过期先返回旧值，后台刷新；接口不再偶发 5.9 秒阻塞。
