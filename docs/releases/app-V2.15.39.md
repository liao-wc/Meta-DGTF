# App V2.15.39（2026-11-19）

## 文件/工作流权限门禁
- executor_port.apply_action 支持 permission；read-only 下 ACTION_OPS 全部拒绝。
- workflow_engine.run_pipeline 支持 permission；read-only 拒绝 writes 阶段。
- 新增 executor/workflow 权限单测。
- 修复 DSH reuse 测试漂移（jobs 已从 planned → partial）。

## 验证
- SA 全量 594/594
- App 自测目标 536/0
## 复用增量
- executor_port 只读权限门禁（写/命令）。
- workflow_engine 只读权限拒绝 writes 阶段。
- mcp_manager / token_meter 模块与测试。
- 全量测试 594/594。