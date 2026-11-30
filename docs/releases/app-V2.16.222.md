# Meta-DGTF App V2.16.222

## health full SWR

- /api/health?full=1 不再同步重算；旧值立即返回并后台刷新。
- 冷启动无 full 缓存时回退 fast health，避免首请求阻塞。
- 同一时刻只跑一个后台 full health 刷新。
