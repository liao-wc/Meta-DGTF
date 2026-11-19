# App V2.15.51（2026-11-19）

## 写入校验 + 前端落盘证据
- 写后真实读回：bytes + sha256 + verified。
- run 输出带 tools/evidence；前端显示「写入校验：path · NB · sha256 ...」。
- 实测 tmp/write_ui_probe.txt：8B，sha256 436448c6563c61ae...，verified=true。
- 显式写入快路径：总耗时 5.5–6.4s，写盘 3–81ms。

## 验证
- test_sa_core 13 tests PASS
- UI 写入校验 PASS
## 真实能力覆盖矩阵（补充）
- 16/16 sheet-page views 可打开。
- 24/24 低风险无参 App 操作可执行（含 skip=requires_args 单列）。
- 5/5 边界：read-only 读操作、4 并发读、源码路径拒绝、路径穿越拒绝、绝对路径拒绝。
- 修复：tmp/../evil.txt 穿越可绕过白名单 → 已归一化并拒绝。
- 证据：docs/reports/real_capability_matrix_20261119_233502.json
