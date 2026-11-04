# 三 policy 过程读数对比（2026-11-04）

> 不同问题上的真实 pack 过程对比；不是同题质量 A/B。

| policy | tokens | calls | views | zero | tension | integration | generativity | falsifiability |
|---|---:|---:|---:|---|---:|---|---:|---|
| descend | 69906 | 56 | 2 | unclassified_zero | 0 | closure_candidate | 4 | false |
| ascend | 80566 | 60 | 2 | unclassified_zero | 0 | closure_candidate | 5 | false |
| dialectic | 216906 | 152 | 4 | unclassified_zero | 0 | reconstruction | 11 | true |

## 读数含义

- dialectic 出现 reconstruction、generativity 11、falsifiability true；
- descend/ascend 为 closure_candidate、falsifiability false；
- 但三者问题不同，不能据此证明 dialectic 质量更好；
- dialectic token 成本约为另两者 2.7–3.1 倍；
- 所有 policy 的 zero 都还是 unclassified_zero，说明 0 分类仍不足。

## 边界

- 非同题 A/B；
- 不是质量分；
- 不能据此决定默认 policy。
