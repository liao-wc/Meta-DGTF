# DSH 巡检报告 · 历史领域（按用户指令跳过真跑）

时间：2026-11-05T11:05:00+08:00
题目：考古工作“十五五”规划将重点推进哪些项目？
状态：本轮真跑按用户指令跳过

## 检查项

- App 2.3.13 / Engine 2.3.1 / commit e457e5d
- 生产 App 8765：正常
- App 全方位检查：PASS
- App 系统整体状态检查：PASS
- 全产物库审计：PASS
- 提案逐条自审：43 条 pending
- 技术知识 triage：PASS，actionable_without_action=0
- 热门话题九领域：已联网核实并更新
- 工作区：本轮未修改源码
- 巡检轮换：下一领域=历史；本轮按用户指令不执行真跑

## 修复项

- 本轮无源码修复。
- 已取消巡检期间启动的 running 任务，避免继续消耗。
- 已更新热门话题九领域 fetched_at / verified_by。
- 已更新 dgtf_memory/patrol_state.json 与 patrol_history.jsonl，记录 skipped_by_user。

## 本轮真跑

- 按用户明确指令“先不真跑”执行：未完成真实推理任务。
- 已取消 running 任务。
- 未记录质量分、token、调用数、墙钟与成本窗口。
- 下一轮轮换仍为历史领域。

## 验证结果

- App 全方位检查：PASS
- App 系统检查：PASS
- 全产物库审计：PASS
- 技术知识 triage：PASS
- 提案自审：PASS
- 热门话题九领域：已更新
- 巡检报告门禁：PASS
- 文件完整性：PASS，bad=0
- App 版本一致性：PASS
- 完成回执：已写 guard_receipt.json

## 待人工确认风险

1. 1 条 high 风险提案未自动处理，需人工审查。
2. 7 条 needs_controlled_eval 提案需受控评测。
3. 本轮无真实运行结果，历史领域质量/成本仍为空。
4. 历史领域已连续两轮跳过真跑，后续需补跑或明确取消轮换。
5. DSH 入口已固定在当前会话；如需切换会话需手动更新 dsh_current_pin.json。
