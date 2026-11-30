# Meta-DGTF App V2.16.229

## 稳定访问 token

- 根因：默认每次启动随机生成新 token，旧书签/旧客户端重启后 401，表现为“App 打不开”。
- 修复：启动时优先读取并复用 dgtf_memory/.access_token；仅文件不存在才生成。
- 显式 --token 与环境变量优先级不变。
