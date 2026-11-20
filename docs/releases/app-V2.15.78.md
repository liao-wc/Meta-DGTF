# App V2.15.78（2026-11-20）

## 全局性能优化 Round 7（产物索引增量重建）
- 产物索引签名变化时不再全量重解析：按「文件名 + mtime」与落盘记录增量合并，
  只解析新增/改过的文件。实测 outputs 4167 个产物：
  **全量重建 22,538ms → 增量 190-212ms**；无变化时命中 TTL 直接 0ms。
- 全量重建（落盘缓存缺失/首次构建）改为 8 线程并行解析：**22.5s → 3.9s**。
- scan() 的 TTL 10s，且一次 stat 同时产出文件清单/签名/mtime 表（原来增量路径
  重复 stat 两遍）。
- 检索/统计语义不变：4167 条记录、facets 与 search 结果一致。
- mock 产物回收改为后台线程（冷启动扫描 ~758ms → 0ms 阻塞）；/api/outputs 与 /api/config 均不再被维护动作拖住。

## 验证
- /api/outputs 与 /api/outputs/facets 回归；oi.search / oi.stats 结果正常。
- 收尾跑 app_full_check / 系统检查 / fast_gate。
