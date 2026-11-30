# App 2.16.208 DSH RPC 根治验证

## 变更

- _dsh_current_rpc：进程内单飞锁 + 忙时快速失败 + 8 秒超时熔断。
- deep health 缓存优先，后台刷新；不再同步 20 秒。
- 健康探测超时 2.5/4 秒，最多 2 次。
- health 返回 rpc_client 诊断字段。
- 守护回执超时 1200 秒；守护会话轮换时自动清旧回执。

## 实测

- 加固前 deep health：约 11.4 秒。
- 加固后 deep health：107ms / 9ms / 12ms 量级。
- DSH 忙时快速返回 rpc_busy；恢复后后台自动转 ok。
- App health warnings=[]。
