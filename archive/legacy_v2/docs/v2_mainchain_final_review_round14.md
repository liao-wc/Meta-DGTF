# V2 主链与状态机最终复核（Round 14）

## 主题

把 Super-Agent 的自动复核修复能力下沉为 V2 主链/状态机通用能力。

## 新增

- dgtf_engine/dgtf_v2/final_review.py
  - review_and_repair(question, answer, review_fn, repair_fn, max_repairs=2)
  - 输出 review/negative/reviews/repairs/review_repairs/repair_deltas/repair_delta_sum
  - 纯编排，不绑定 LLM
- LayerScheduler.note_review(review)
  - snapshot() 增加 review 字段
- Orchestrator.run(..., review_fn=None, repair_fn=None)
  - RunReport.review
  - 主链 markdown 可被复核修订

## 测试

- dgtf_v2/tests_final_review.py：4 PASS
  - 负向判定
  - 修复后通过
  - 修复上限阻断
  - Orchestrator + LayerScheduler 记录
- 相关主链测试：31/31 PASS + 4 PASS

## 边界

- 默认不启用 review_fn，不改变现有主链行为
- V1 生产链配置未改动
- 仅新增可选 V2 主链能力
