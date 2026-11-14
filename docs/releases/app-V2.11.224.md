# App V2.11.224 发布说明

日期：2026-11-14
主题：统一控制文件瘦身（1.06 GB → 0.1 MB），根治请求延迟

## 改动

- 新增 `_unified_control_slim()`：保存时丢弃 run 中的大字段（steps/unified/four_loop/route_decision/components/mandate/source_context/worker_dir/recent_runs），并把 `final` 截断到 1200 字；
- `_unified_control_save` 对 `latest` 与最近 50 条 runs 统一瘦身；
- 运维脚本 `scripts/prune_unified_control.py`：一次性收敛历史文件（实测 **1058 MB → 0.1 MB**，48 条保留，15.5s）；
- 背景：`super_agent_unified_control.json` 膨胀到 1.06 GB，每次 load/save 都要读写 1GB JSON，导致 `/unified/run` 等请求 40–70s、App 内存 12GB、CPU 满载；
- 版本 2.11.223 → 2.11.224。

## 验证

- 瘦身后控制文件 0.1 MB；`py_compile` 通过；待重启后复测请求时延（预期亚秒级）。
