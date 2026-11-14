# App V2.11.195 发布说明

日期：2026-11-14
主题：CADF 上下文裁剪受控 A/B（首轮）

## 目的

评估 CADF 式动态上下文裁剪能否在降低 token 的同时保持答案正确。

## 实验

新增：

scripts/context_ab_experiment.py

- 3 个带编号事实；
- 全长上下文约 1860 prompt tokens；
- baseline 全文 vs pruned 仅相关片段；
- 同模型、temperature=0。

## 结果

token：

baseline = 5666
pruned = 1597
降幅 = 71.8%

wall：

baseline ≈1.8s/题
pruned ≈1.0s/题

但本地模型返回的是 guard JSON：

{"suspicious_candidates":...}

不是答案，因此两侧正确率都是 0/3，无法证明质量等价。

## 结论

needs_review：token 降幅明确，但质量等价未证明，本轮不接入 CADF。

产物：

docs/context_ab_latest.json

版本号 2.11.194 → 2.11.195，缓存标记 2.11.195-cadf-ab。
