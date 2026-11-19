# App V2.15.38（2026-11-19）

## 只读权限阻止写操作 + 真实备份 E2E
- ActionRuntime read-only 下 app_operation POST 直接 blocked=read_only_operation。
- run_command 原有 read_only_permission 保留。
- 真实执行备份创建 + 校验：150 文件，bad=[]。
- 证据 docs/reports/real_ops_e2e_20261119.json。
- 未执行恢复，避免破坏性操作。

## 验证
- SA 全量 581/581
- App 自测目标 529/0