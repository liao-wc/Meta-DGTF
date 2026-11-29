# Meta-DGTF App V2.16.160

## 修复

- DSH health 快照在缓存命中时也同步持久化 base，
  避免 App 重启后继续探旧端口；
- 配合 2.16.159 的强制重扫/长超时复验，形成完整自愈链。

## 实测
```text
dsh_web_url.txt 改回 63262 → _dsh_health_snapshot(deep=True)：
  state=ok
  base=http://127.0.0.1:49597
  file=http://127.0.0.1:49597
```