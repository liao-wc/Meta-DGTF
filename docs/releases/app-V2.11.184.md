# App V2.11.184 发布说明

日期：2026-11-14
主题：提案待审统计口径修正

## 问题

review_pending_proposals 把 54 条 closed knowledge observation 误计为 pending，
导致长期显示“54 条 pending 提案待人工确认”。

## 修复

- pending 只统计：
  - pending
  - human_confirmation_required
- 纳入 human_confirmation_required 自审；
- closed knowledge observation 单独计数；
- 输出新增 reviewed_total / closed_observations。

## 真实结果

pending = 2
human_confirmation_required = 2
closed_observations = 54
reviewed_total = 56
auto_fix_candidates = 0

两条人工确认提案：

1. 清理 _audit_tmp 临时审计文件（低风险维护）
2. CADF 动态上下文裁剪 A/B（技术知识，需受控评估）

## 版本

2.11.183 → 2.11.184
缓存标记：2.11.184-proposal-counts
