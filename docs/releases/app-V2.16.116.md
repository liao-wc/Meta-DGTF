# App V2.16.116（2026-11-24）

## 启动性能：59s → 4.45s
- 根因：serve 前同步执行 _sa_full_access_bootstrap(force=True)，DSH 全量授权阻塞约 60s。
- 改为后台线程 sa-full-access-warm，HTTP 先可用，授权后台应用。
- 冷启动健康实测从 59.2s/61.4s 降到 4.45s。