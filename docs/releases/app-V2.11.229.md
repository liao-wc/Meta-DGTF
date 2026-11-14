# App V2.11.229 发布说明

日期：2026-11-14
主题：answer_gates 顺序热修与全量回归

## 修复

1. answer_at_stop 写入最终停止点答案后，重算 quality.answer_gates，
   修复 relevance=empty 的假空答案。
2. early_solve 注入早期答案后，同样重算 answer_gates。
3. 新增 early_solve 门控回归测试。

## 实验证据

- health web 真跑：relevance=ok（数字锚命中答案）；
- 新 pack 不再进入 ordering suspect；
- 历史 32 个旧 pack 保留原状不回写。

## 验证

FAST GATE：32/32 PASS

full34：34/34 PASS（热修后）

silent14：14/14 PASS

## 发布

版本号 2.11.228 → 2.11.229。
