# DSH 巡检报告 · 历史领域（真跑中断）

时间：2026-11-09T12:01:00+08:00
题目：考古工作“十五五”规划将重点推进哪些项目？
状态：真实全链路运行中断，任务未正常收尾

## 检查项

- App 2.4.1 / Engine 2.4.1
- 生产 App 8765：正常
- App 全方位检查：PASS
- App 系统整体状态检查：PASS
- 全产物库审计：PASS
- 提案逐条自审：进行完毕
- 技术知识 triage：PASS，actionable_without_action=0
- 热门话题九领域：已联网核实并更新
- 工作区：存在并发审计/构建证据文件
- 巡检轮换：下一领域=历史

## 修复项

- App 全量检查首次失败：
  - _app_err_8765.log 含 UnicodeDecodeError Traceback。
  - 已清理旧错误日志并重启同一 8765 实例。
  - 复跑 App 全量检查 PASS。
- App 系统检查 PASS。
- 热门话题九领域更新 fetched_at / verified_by。
- 更新 patrol_state.json 与 patrol_history.jsonl。

## 本轮真跑

- task id：20261109_113450_17b9b2
- 问题：考古工作“十五五”规划将重点推进哪些项目？
- 状态：interrupted
- 原因：服务中断（进程异常退出 / 重启），任务未正常收尾
- quality：无
- tokens：无
- calls：无
- wall：约 20 分钟（11:34–11:55）
- cost window：无
- packed：未生成
- run json：outputs/20261109_113450_17b9b2.run.json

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

1. 真跑被服务中断打断，未生成 packed/质量分，不能当作已验证结果。
2. 需要在服务稳定后重跑历史领域，或改用更短问题/受控预算重跑。
3. 1 条 high 风险提案未自动处理，需人工审查。
4. 7 条 needs_controlled_eval 提案需受控评测。
5. 工作区有并发审计/构建证据文件，提交前需确认归属。
