# App V2.10.99（2026-11-11，PATCH · 自改进记忆可视化）

## 改动

- self_check 新增 self_improve_advisories 记忆条数。
- 架构页“记忆”行显示自改进建议条数。
- 自改进建议持久化到 dgtf_memory/self_improve_advisories.jsonl。
- mission worker 保持按 slot 单实例。

## 验证

- self_check advisories：PASS
- 架构页记忆行：PASS
- 自改进任务 done：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
