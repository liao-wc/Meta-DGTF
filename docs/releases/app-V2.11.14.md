# App V2.11.14（2026-11-11，PATCH · 历史自改进失败归档）

## 改动

- 新增历史自改进失败归档脚本。
- 49 个历史失效 mission 归档为 cancelled。
- 51 条历史失效 Critique 归档为 resolved。
- failed 计数 54 → 3。
- 备份与审计记录保留。

## 验证

- /api/agent/critiques failed=3 resolved=51：PASS
- failed_recent=0：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
