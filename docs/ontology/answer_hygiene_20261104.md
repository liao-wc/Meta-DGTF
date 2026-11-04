# 答案卫生检查（2026-11-04）

新增 `answer_hygiene`：
- 扫描 answer/views 中的模板泄漏标记：===WEB-NEED===、显化说明、模板、SQL、python；
- 扫描危险成功标记：clean=True、4/4 达标、过程门、所有行动；
- 输出 clean/markers/danger_claims；
- 只检测，不自动改答案语义；

真实 dialectic pack：markers=[===WEB-NEED===]，clean=false。

## 边界
- 这是启发式，不是语义评审；
- 尚未自动清洗/阻断；
- 下一步应把 hygiene=false 作为 answer_ready 的前置条件。
