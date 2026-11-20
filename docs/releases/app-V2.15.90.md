# App V2.15.90（2026-11-20）

## 全局性能优化 Round 18（检索库 clusters 引用化，响应再减半）
- `/api/library/web` 的 `clusters` 与 `hits` 各带一份完整命中（claim 很长）⇒ 1.37MB。
  现在默认 `clusters.items` 只放 hits 下标（`cluster_items: "refs"`），
  前端 `resolveClusterItems()` 解析回对象；响应约减半。
- 兼容：`?cluster_full=1` 仍返回完整 clusters 对象；`?groups=1` 仍可拿 groups。

## 验证
- 前端解析函数含 children 递归；App 全检的 UI 自动化会加载真实页面验证。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
