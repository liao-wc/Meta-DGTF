# App V2.15.11（2026-11-18）

## SA 人工反馈增强
- 人类签署页 SA 反馈支持搜索 run_id / 任务 / mode。
- GET /api/sa/feedback 支持 q / limit / offset，并按 run_id 去重取最新。
- 同一 run 同评级同备注重复提交幂等，不重复 Q 更新。
- FeedbackMemory.recommend 支持 UCB 探索（feedback_rl_explore 显式开启）。
- 新增 list_runs / human feedback 幂等 / UCB 测试。

## 验证
- SA 全量单测：见本轮最终数字
- fast_gate：见本轮最终数字
- App 2.15.11
