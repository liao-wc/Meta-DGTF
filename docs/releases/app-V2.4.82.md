# App 2.4.82（2026-11-10，PATCH · 生产修复建议）

## 主题

生产产物复核负向时给出可执行的修复建议。

## 改动

- production_adapter.review_packed 增加 repair_hints
- 空答案 → 检查 self_text/最终答案落盘
- 空层 → 检查 route/views 层级记录
- App「生产适配」显示修复建议

## 验证

- adapter tests 2 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除 repair_hints；缓存串回退 2.4.81。
