# 续作第15轮：needs_human 安全边界与审计回执

## 实现

- learning_loop API 增加：
  needs_human_remediations / failed_remediations。
- 学习报告同步这两个计数。
- 未知复发 handler 显式 needs_human，不自动修改。
- 发现并修复审计缺口：manual_review 分支提前 continue，未写修复回执。
  现在 needs_human 也写 receipt（verified=false, needs_human=true）。

## 测试

- test_lesson_remediation.py：2 passed。

## API 验证

- summary 字段齐全。
- 当前：needs_human=0，failed=0，open=0，resolved=1。

## 发布

- App 2.16.294 / 2.16.295。