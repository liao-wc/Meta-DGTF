# App V2.15.44（2026-11-19）

## Trace 查看器 + 文件回滚 + quick gate 稳定化
- 配置页 Trace 查询：route-/act- trace_id 读取完整 JSON。
- delete_file 写 trash 元数据；restore_trash 恢复原路径。
- 回滚单测：write→delete→restore 内容一致。
- quick_round_gate 改为串行：unit → app_selftest → sync numbers → fast_gate → 其余。
- 避免并行导致 pycache WinError5 / snapshot 假红；失败只重试 fast_gate/file_integrity。

## 验证
- quick gate 目标 PASS