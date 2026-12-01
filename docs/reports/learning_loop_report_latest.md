# 学习闭环报告

生成：2026-12-01T19:27:39

## 汇总

```text
lessons = 10
validated = 10
recurring = 0
observing = 0
skills = 27
skills_active = 19
skills_candidate = 3
retrieval_total = 33
retrieval_hit_ratio = 0.939
retrieval_relevant_ratio = 0.939
repair_receipts = 2
repair_verified = 1
open_remediations = 0
resolved_remediations = 1
needs_human_remediations = 1
failed_remediations = 0
```

## 最近教训

- [validated] rejected：App184 self-iteration probe 20261130 (harmless)（checks=43, rec=0）
- [validated] failed：App184 self-iteration probe 20261130（checks=43, rec=0）
- [validated] failed：App184 self-iteration probe 20261130（checks=43, rec=0）
- [validated] rejected：reject path e2e（checks=43, rec=0）
- [validated] rejected：M3 API probe: add harmless evidence note（checks=43, rec=0）
- [validated] failed：M3 API probe: add harmless evidence note（checks=43, rec=0）
- [validated] failed：M3 API probe: add harmless evidence note（checks=43, rec=0）
- [validated] dispatch 未知后端触发 AttributeError（checks=18, rec=0）
- [validated] 答案门数字锚用子串比较导致数值误判（checks=13, rec=0）
- [validated] LLM DAG 计划引用不存在脚本且忽略先后依赖（checks=6, rec=0）

## 修复回执

- resolved → lesson-bb1c2ac024f96967（verified=True, handler=verify_unknown_backend）
- needs_human → lesson-cae61e40fce68f85（verified=False, handler=manual_review）
