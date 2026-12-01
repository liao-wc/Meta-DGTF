# 新目标第5轮：autopilot 消费项目规则

## 实现

- autopilot 读取 project_rules.jsonl active 规则。
- feedback-stall → self_feedback + self_cycle。
- coverage-gap → 保持直证门，不重复常规重试。
- pending-rise → 知识提案清理。
- 动作 6h 节流；新增 action=apply_rules。
- App 2.16.248。

## 验证

- coverage-gap 规则在启动周期被消费（保持门）。
- 临时 feedback-stall 规则：
  applied=feedback_self_cycle。
  feedback runs 892 → 893。
  测试规则已恢复删除。
- storage 冷启动告警经 action=storage 刷新后 health=[]。

## 状态

- 项目规则库已进入自动执行闭环。