# App V2.16.17（2026-11-23）

## M0 自主循环基础修复
- GoalStore 增加 owner_pid/heartbeat_at 与 recover_stale。
- AutonomyLoop 每 60s 恢复无租约/owner 已死的 active 目标：近期可重试的回到 pending，过旧/超次数的标记 failed 并留证据。
- 实测：113 个目标中 37 个遗留 active 已清理，pending 1，active 0；不再阻塞新目标。

## M1 Self Kernel v1
- 新增 dgtf_super_agent/src/self_kernel.py。
- 持久状态 dgtf_memory/self/state.json + journal.jsonl。
- 能力清单、健康、限制、目标、技能、记忆摘要、最近任务。
- 自指问答：你是谁/能做什么/限制/目标/最近学到/为什么/最近经历/意识。
- 不知道会明确说不知道；意识问题明确“功能性自我模型，不声称主观意识”。
- 新增 /api/self/status、/journal、/capabilities、/reflect、/control。
- App 增加“自我模型”面板（刷新/暂停/恢复/停止）。
- SA 统一入口优先走 self_kernel 回答，不经过 DSH 猜测。

## 实测
- 你是谁 → owner=sa_self_kernel，身份/身体/版本/边界正确。
- 你能做什么 → 13 项能力清单。
- 你有意识吗 → 明确功能性自我模型，无主观意识证据。
- 你最近学到什么 → 技能库 24 条及最近类别。