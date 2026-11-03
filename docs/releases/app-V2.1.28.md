# App V2.1.28 发布说明

发布日期：2026-11-03

上一版：App 2.1.27

## 主题

DSH 守卫新增 pending 提案逐条自审、复评、风险分级与落地判断。

## 改动

- 新增 scripts/review_pending_proposals.py。
- 审查 pending 提案和已关闭的知识提案，输出 self_review。
- 风险分为 low/medium/high；自动修复候选单独标记。
- 高风险/需人工项重开为 pending 等待人工确认。
- 输出 docs/proposals_self_review_latest.json 与 docs/reports/proposals_self_review_*.md。
- DSH 守护 prompt 增加每轮提案自审要求。

## 当前结果

- 43 条知识提案逐条审查。
- actionable 1 / evaluate 7 / observe 35。
- 自动修复候选 0；需人工确认 43。
- 高风险 1、中风险 7，已重开为 pending。

## 验证

- review_pending_proposals.py 输出完整。
- App 全方位检查；selftest；版本一致性；文件完整性。

## 静态缓存

2.1.28-proposalreview
