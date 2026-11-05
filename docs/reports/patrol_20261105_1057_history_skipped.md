# DSH 巡检报告 · 历史领域（按用户指令跳过真跑）

时间：2026-11-05T11:00:00+08:00
题目：考古工作“十五五”规划将重点推进哪些项目？
状态：本轮真跑按用户指令跳过

## 检查项

- App 2.3.13 / Engine 2.3.1 / commit f156df2
- 生产 App 8765：重启后正常
- App 全方位检查：PASS
- App 系统整体状态检查：PASS
- 全产物库审计：PASS
- 提案逐条自审：43 条 pending
- 技术知识 triage：PASS，actionable_without_action=0
- 热门话题九领域：已联网核实并更新
- 工作区：git status 干净
- 巡检轮换：下一领域=历史；本轮按用户指令不执行真跑

## 修复项

- 侧边栏「进入新版本」按钮：
  - 点击时不再二次请求版本接口并立即隐藏按钮。
  - 使用已缓存 latest/url/backend 状态，点击后保持可见并显示「正在进入新版本…」。
- DSH 入口固定当前会话：
  - 新增 dgtf_memory/dsh_current_pin.json。
  - 后续 DSH 入口/视图优先使用固定会话，避免被新会话或队友会话抢走。
  - 固定会话失效时回退并重新固定。
- App 版本升至 2.3.13，静态缓存串 2.3.13-version-entry。
- 已用 dry-run 验证 DSH 入口连续两次返回同一 session_id，pin 文件已生成。

## 本轮真跑

- 按用户明确指令“这次先不跑”执行：未启动新的真实推理任务。
- 已取消巡检期间遗留的 running 任务，避免继续消耗。
- 未记录质量分、token、调用数、墙钟与成本窗口。
- 下一轮轮换仍为历史领域。

## 验证结果

- App 全方位检查：PASS
- App 系统检查：PASS
- 全产物库审计：PASS
- 技术知识 triage：PASS
- 提案自审：PASS
- 热门话题九领域：已更新
- DSH 固定会话 dry-run：PASS（两次 session_id 一致）
- 前端语法 node --check：PASS
- 文件完整性：PASS（bad=0）
- App 版本一致性：PASS
- 巡检报告门禁：PASS
- 完成回执：已写 guard_receipt.json

## 待人工确认风险

1. 1 条 high 风险提案未自动处理，需人工审查。
2. 7 条 needs_controlled_eval 提案需受控评测。
3. 本轮无真实运行结果，历史领域质量/成本仍为空，不能当作已验证。
4. 工作区历史并发提交较多，建议后续巡检前先冻结工作区。
5. DSH 固定会话一旦写入 pin，后续如需切换会话必须手动删除或更新 dsh_current_pin.json。
