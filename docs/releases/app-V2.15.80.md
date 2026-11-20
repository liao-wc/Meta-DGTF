# App V2.15.80（2026-11-20）

## 全局性能优化 Round 9（静态资源 304 + 读数台预热）
- 静态资源（app.js 1.05MB / style.css 245KB / index.html 102KB）改为
  ETag + Cache-Control: no-cache：浏览器重载发条件请求，未变化直接 304，
  省掉最多 ~1.4MB 重复传输；文件一变 ETag 变，立刻回到新版本（不会拿到旧缓存）。
- 读数台冷启动 dash.scan() 实测 ~2.4s（首次全量），加入 App 启动后台预热；
  用户打开读数台时只剩聚合（~0.1-0.2s）。
- 均为读路径/传输层优化，不改接口字段与业务语义。

## 验证
- 304 判定：If-None-Match 命中返回 304 且无正文；ETag 随 (mtime,size) 失效。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
