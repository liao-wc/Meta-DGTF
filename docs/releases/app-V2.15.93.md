# App V2.15.93（2026-11-20）

## Round 21（全量验收回归 + R45 自检适配）
- 第十八轮把 `/api/library/web` 的 clusters 改为 hits 下标引用后，
  `app_selftest` 里「R45 服务端按任务聚类」仍按旧源码字符串匹配 `"clusters": lib.cluster_groups(_flat)`
  ⇒ 全量验收 app_selftest 判红（功能实际正常）。已把判据改为语义检查：
  `cluster_groups(_lib)` 定义存在 + 服务端调用 `lib.cluster_groups(_flat)` + 响应含 `clusters`。
- 全量验收（final_acceptance）：**PASS 44 / SKIP 3 / FAIL 2**，其中：
  · app_selftest 已修复并复跑 PASS 582 / FAIL 0；
  · sa_arch_e2e 实际执行后判红（dispatch 路径未产出 publication/11 层架构结果），
    该步骤以往因服务不在线记 SKIP，属功能/集成问题，非本轮性能改动引入；已记录待功能修复。
- 验收耗时 2,070s（34.5min），其中 fused_full_chain 单步 1,232s（真实融合跑），
  后续可评估该步骤的缓存/抽样策略以缩短验收反馈时间。

## 验证
- app_selftest 复跑：PASS 582 / FAIL 0；收尾再跑 app_full_check / fast_gate / perf gate。
