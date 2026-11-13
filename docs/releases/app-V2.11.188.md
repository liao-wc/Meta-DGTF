# App V2.11.188 发布说明

日期：2026-11-14
主题：经验反馈闭环

## 改动

experience journal：

- 新增 feedback(run_id, rating, note)；
- rating 1..5，自动 clamp；
- 质量更新：

  new = min(1, fixed) = 0.6*old + 0.4*(rating/5)

- 每条经验保留最近 20 条反馈；
- 新增 API：

  POST /api/super_agent/experience/feedback

## 验证

experience_feedback 单元：

feedback.ok              PASS
feedback.quality_up      PASS
feedback.count           PASS
feedback.clamp_rating    PASS
feedback.missing         PASS

API 实测：

run_id = sa-4943b85969
quality 0.8 → 0.88
feedback_count = 1

门禁新增 experience_feedback，扩为 31 套。

版本号 2.11.187 → 2.11.188，缓存标记 2.11.188-experience-feedback。
