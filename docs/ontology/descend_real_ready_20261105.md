# 新代码 descend 真跑 ready（2026-11-05）

- 真云 descend；route 1,0；
- **437,935 tokens / 76 calls**；
- goal：start=1, end=0, reached_end=true；
- views：1/0；
- process_standard：descend / 层0 / true；
- **process_ready=true**；
- answer 非空（300+ 字，子问题 1/2/3 均有作答）；
- **answer_ready=true**；
- **answer_quality=verified**；
- reason：非事实题：四层过程合同全达标且答案非空。

## 三 policy 真跑状态
| policy | 真跑 ready | tokens | calls |
|---|---|---:|---:|
| ascend | ✅ verified | 552,531 | 85 |
| descend | ✅ verified | 437,935 | 76 |
| dialectic | ✅ verified/ready（早前） | 1,197,680 | 146 |

## 边界
- verified 是过程合同验证，不是事实正确性；
- 语义未证前提仍在；
- 外部人类盲评仍缺；
- 不代表发版。

证据：docs/descend_real_ready_latest.json。
