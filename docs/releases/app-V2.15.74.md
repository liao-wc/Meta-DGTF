# App V2.15.74（2026-11-20）

## 全局性能优化 Round 3（控制文件瘦身 + staging 直写）
- 统一控制文件历史 run 的 arch 改存摘要（dgtf.arch.digest.v1）：2.43MB → **0.71MB（-71%）**，
  读+解析 125ms → **15ms**，保存 ~65ms；latest 保留完整 arch 供架构面板，
  历史明细仍在 run.json / async store，/api/sa/feedback/run 行为不变。
- staging 落盘改直写（原来每文件 tmp+replace）：每次 run 省 4 次 open + 4 次 replace；
  崩溃只留不完整 staging，审计会判 fail 阻断发布，不破坏「审计通过才发布」语义。
- run.json 去重与归档尺寸沿用 Round 2（17.5KB / 25.4KB）。

## 门禁读数（Round 3 后）
- perf_sa_gate：chat p95 **55.0ms**（Round 1 前 127.9ms，Round 2 后 64-67ms）、p50 43.5ms；
  run.json 17,533B；artifact 25,431B；plan 0.03ms；cold import 128ms。
- pipeline/output 审计 18 PASS；控制文件摘要/最新 arch 回归手工核验（历史 digest、latest 全量）。
