# App V2.1.23 发布说明

发布日期：2026-11-03

上一版：App 2.1.22

## 主题

DSH 守护与 Autopilot 联动。

## 改动

- 守卫每一轮巡检派发前，若 takeover.allow_proposal_autofix=true，先执行安全提案自动修复。
- 只处理 pending/confirmed 提案中 Autopilot 判定为安全的项；高风险仍保留人工。
- 自动修复复用现有 _autofix_workflow：安全分类、fast_gate、针对性验收。
- 修复结果写入 last_autofix_at / last_autofix，并通过 /api/dsh/guard 的 autofix 字段可见。
- Agent 面板守护提示更新：安全提案由 Autopilot 联动自动修复。

## 验证

- 无 pending 提案时：scan pending=0，run skipped=no safe proposal。
- 模拟 safe proposal 时：联动调用 _autofix_workflow，参数 autopilot=true。
- App 全方位检查、selftest、版本一致性、fast_gate。

## 静态缓存

2.1.23-guardlink
