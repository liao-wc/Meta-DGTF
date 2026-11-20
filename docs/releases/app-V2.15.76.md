# App V2.15.76（2026-11-20）

## 全局性能优化 Round 5（面板重活缓存 + 启动预热）
- /api/schedule/pareto：按 packed 文件 (mtime,size) 缓存聚合行 + 5s 结果缓存；
  首次 753ms（后台预热），稳态 31ms（原每次 ~790ms）。
- /api/consistency：EML 状态 10s 缓存、配对 A/B 10s 缓存、上下文追踪 5s 缓存；
  首次 704ms → 136ms，稳态 40ms；端点再套 5s 缓存。
- /api/schedule/v2：v2_events.jsonl（6.6MB）解析结果按 (mtime,size) 缓存；
  首次 363ms → 25ms 稳态；端点 3s 缓存。
- /api/outputs：scan() 增加 2s TTL（目录签名要 stat 1400+ 文件，单次 ~175ms），
  检索结果 3s 缓存；首次 190ms → 18ms 稳态。
- /api/schedule/v2/online：reconcile+summary 2s 缓存（原 ~102ms）。
- 提案缓存从「深拷贝解析结果」改为「缓存原文、每次新 parse」：
  300 条列表 96ms → 34ms，且无共享可变对象风险。
- App 启动后台预热扩展到 Pareto/一致性/V2 事件/产物检索，首点不再等冷启动。

## 验证
- 全量验收沿用 Round 4 的 40/9/0；本轮收尾复跑 App 全检/系统检查/fast_gate。
- 函数级实测：pareto 753→31ms、consistency 704→40ms、v2 363→25ms、
  outputs 190→18ms、EML 450→0ms、配对 A/B 78→0ms、上下文 34→0ms。
