# App V2.15.17（2026-11-19）

## 继续完善 1/2/4/5/6/7/8
- EML 语义历史压缩：只保留每个 key 最新 semantic，旧版本归档；热文件 14.5MB → 3.2MB。
- 向量召回升级：本地 BGE embedding（127.0.0.1:8771，512 维，LRU），失败回退哈希向量。
- DSec-lite 沙箱：临时 cwd、最小环境、Job 进程树、超时、stdin、审计。
- SA 执行任意命令：POST /api/sa/exec（高风险需 allow_risk）。
- complex_live：任务 4-6 真实 DeepSeek 证据 3/3，可重放。
- 机器级无头安装器已实际安装。
- 工作区：删除根级 scratch 文件，恢复验收用的 _mk_* 脚本。

## 验证
- SA 全量 393/393
- 语义 GC/embedding/DSec 测试通过
- complex 4-6 replay PASS
