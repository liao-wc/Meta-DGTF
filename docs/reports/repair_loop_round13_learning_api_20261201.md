# 续作第13轮：学习闭环 API 与报告产物

## 新增

- GET /api/self/learning_loop
  返回 summary、最近教训、active 技能、修复回执、remediation。
- scripts/learning_loop_report.py
  生成 docs/reports/learning_loop_report_latest.md/json。

## 实时结果

- lessons=9，validated=9，recurring=0。
- skills=25，active=17，candidate=3。
- retrieval_total=24，hit=1.0，relevant=1.0。
- repair_receipts=1，verified=1。
- remediation：open=0，resolved=1。
- API 返回 lessons_recent=5 / active_skills=17 / receipts=1 / rems=1。

## 发布

- App 2.16.292。
- health warnings=[]，余额 ¥17.83。