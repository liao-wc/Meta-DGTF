# App V2.15.86（2026-11-20）

## 全局性能优化 Round 14（联网检索库响应瘦身）
- `/api/library/web` 默认不再下发 `groups`：它与 `clusters` 是同一批分组的复制，
  在 2MB 响应里约占 0.6MB；当前前端在缺少 groups 时用 `groupHitsLocal(webHits)`
  本地重建，行为一致。老调用方带 `?groups=1` 仍可拿到 groups。
- 响应字段：items / hits / clusters（+ 可选 groups），字段语义不变。

## 验证
- 旧调用方（selftest 只断言 items 列表）不受影响；收尾跑 App 全检/门禁。
