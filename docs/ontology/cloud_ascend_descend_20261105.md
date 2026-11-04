# 云 ascend / descend 终点验证（2026-11-05）

## ascend
- 真云；route 0,1；
- goal：start=0, end=1, reached_end=true；
- views：0 / 1；
- 348,116 tokens / 61 calls；
- answer_available=true；
- quality=unverified；ready=false（过程合同未过）。

## descend
- 真云；route 1,0；
- goal：start=1, end=0, reached_end=true；
- views：1 / 0；
- 343,609 tokens / 63 calls；
- answer_available=true；
- quality=unverified；ready=false（过程合同未过）。

## 结论
- 三 policy 的**终点**现在都有真云证据：
  - ascend → 1；
  - descend → 0；
  - dialectic → all（此前 146 calls / 1,197,680 tokens，verified/ready）。
- ascend/descend 云跑均被预算截断，因此 ready=false；
- 不能据此宣称三 policy 质量都过。

证据：docs/cloud_endpoints_ascend_descend_latest.json。
