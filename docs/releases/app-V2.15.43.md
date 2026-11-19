# App V2.15.43（2026-11-19）

## 文件回滚 + Trace 查看器
- delete_file 写入 trash 元数据，新增 restore_trash 可恢复原路径。
- 真实回滚单测：write → delete → restore，内容一致。
- 配置页新增 Trace 查询：route-/act- trace_id 读取并展示 JSON。
- 实测 route-3641513463a2 → backend_route/selected=dsh/candidates。

## 验证
- quick gate 目标 PASS