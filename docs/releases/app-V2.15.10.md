# App V2.15.10（2026-11-18）

## 人类签署页新增 SA 人工反馈
- 人类签署页面新增独立「SA 人工反馈」区块。
- 与人类签署账本分离：反馈只进入自反馈 RL/Q，不改签署结论。
- 列出最近 SA run：run_id / task / mode / ok / reward / human_rating。
- 选择 run 后可给 -1 / 0 / +1 评级和备注。
- 后端：
  - GET /api/sa/feedback
  - POST /api/sa/feedback
- FeedbackMemory.add_human_feedback 写入 human_feedback.jsonl 并更新 Q。

## 验证
- SA 全量单测 349/349 PASS（skipped=1）
- fast_gate 37/0
- App 2.15.10
