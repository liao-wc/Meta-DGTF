# App V2.15.51（2026-11-19）

## 写入校验 + 前端落盘证据
- 写后真实读回：bytes + sha256 + verified。
- run 输出带 tools/evidence；前端显示「写入校验：path · NB · sha256 ...」。
- 实测 tmp/write_ui_probe.txt：8B，sha256 436448c6563c61ae...，verified=true。
- 显式写入快路径：总耗时 5.5–6.4s，写盘 3–81ms。

## 验证
- test_sa_core 13 tests PASS
- UI 写入校验 PASS