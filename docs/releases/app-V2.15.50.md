# App V2.15.50（2026-11-19）

## 显式写入快路径 + 源码保护
- 显式「创建文件/写入/保存到/生成」任务先直写，不走模型/DAG。
- 实测：tmp/sa_real_write.txt = hello-from-SA，总耗时 10.37s，后端写盘 79ms。
- 写入目标限制为 tmp/、docs/、artifacts/、dgtf_memory/。
- 源码目录（dgtf_app/、dgtf_super_agent/、scripts/、dgtf_engine/）一律拒绝写入。
- 事故修复：自主任务提到 `dgtf_app/server.py` 时，旧解析把报告写进源码；已恢复 server.py 并加回归测试。

## 验证
- test_sa_core 13 tests PASS
- real_write_fast_e2e PASS