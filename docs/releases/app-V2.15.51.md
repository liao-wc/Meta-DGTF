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

## 并发极限（补充）
- 读并发 4/8/16：全部成功；16 并发 1.46s，p95 1.12s。
- 写并发 8：全部成功；总 25.01s，p50 24.85s（受统一调度串行化影响）。
- 证据：docs/reports/concurrency_stress_20261119_233706.json

## 实机对话框多轮验收（补充）
- 首屏等待 6s 后，通过 App 对话框真实发送三轮：
  1) 读取 docs/acceptance_latest.json → 回答 40/9/0。
  2) 写入 tmp/dialog_accept.md，内容为 passed=40 skipped=9 failed=0。
  3) 读回该文件 → 原样回答 passed=40 skipped=9 failed=0。
- 3/3 PASS；文件内容逐字校验通过。
- 修复：写入内容解析保留空格（此前只写到第一个 token，落成 passed=40）。
- 证据：docs/reports/dialog_acceptance_20261120.json、docs/ui_dialog_acceptance.png
