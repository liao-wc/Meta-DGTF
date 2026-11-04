# 同题三 policy 真跑 A/B（2026-11-04）

问题：如何理解创造与秩序的关系？

| policy | tokens | calls | views | answer | quality | integration | generativity | falsifiability |
|---|---:|---:|---|---|---|---|---:|---|
| descend | 81002 | 61 | 1,0 | false | unverified | closure_candidate | 6 | false |
| ascend | 86830 | 70 | 0,1 | false | unverified | closure_candidate | 7 | false |
| dialectic | 216906 | 152 | 0,1,both,all | false | unverified | reconstruction | 11 | true |

## 结论

- 同题、同本地模型下，三者质量都 unverified，**质量不可比较**；
- dialectic token 约为 descend 2.68 倍、ascend 2.50 倍；
- dialectic 过程读数：reconstruction、generativity 11、falsifiability true；
- descend/ascend 仍是 closure_candidate、falsifiability false；
- 只能作为“过程/成本差异”证据，不能作为“质量优劣”证据。

## 证据
- docs/traversal_policy_same_question_ab_latest.json；
- 原始 pack 归档 _audit_tmp/ls_ab_same_artifacts。
