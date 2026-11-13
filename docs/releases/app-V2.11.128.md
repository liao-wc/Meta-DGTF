# App V2.11.128 发布说明

日期：2026-11-13
主题：子会话目标作用域与主会话不排队

## 问题

- 子会话也收到【当前目标】；
- 子会话被要求 update_goal resume，但后端 _ensure_goal_active 只允许主会话恢复；
- 两者矛盾，导致目标暂停后从子会话看一直未恢复；
- 主会话消息仍使用 queue 语义。

## 修复

- _dsh_entry_wrapped 增加 session_id 参数并透传；
- _dsh_goal_context_block 只在 App 主会话注入目标；
- 子会话不再携带目标块，也不再被要求 resume；
- 主会话消息改为 auto/now 立即提交：
  - 忙碌时 steer 插话；
  - 空闲时立即开始；
  - 返回 delivery=now，界面不再显示“排队执行”；
- 新增：
  GET /api/dsh/goal_scope
  scripts/super_agent_goal_scope_check.py
  scripts/super_agent_main_no_queue_check.py

## 验证

goal_scope:

main.is_main = true
main.goal_injected = true
child.is_main = false
child.goal_injected = false
child.goal_block_chars = 0

main_no_queue:

delivery = now
requested_mode = auto
text 不含“排队”

版本号 2.11.127 → 2.11.128，缓存标记 2.11.128-goal-scope-main-noqueue。
