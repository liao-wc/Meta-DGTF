# App V2.16.60（2026-11-24）

## 硬件感知并行调度
- 新增 hardware_scheduler.py：读取 body_profile 建议 workers，结合实时 CPU 负载/可用内存降级。
- 真实 CPU Benchmark：8 个 SHA256 任务，串行 vs ProcessPool 并行。
- 实测：workers=5，serial 3.315s，parallel 2.012s，speedup 1.65x（当前 CPU 负载约 89%）。
- 结果写入 compute 事实与 journal；AutonomyLoop 每小时执行；GET/POST /api/self/compute；心跳含 compute。
- Self 能力新增 compute_scheduler。

## 边界
- 并行度受实时负载限制；不盲目开满核心。