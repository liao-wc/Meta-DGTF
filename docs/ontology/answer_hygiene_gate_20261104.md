# 答案卫生门（2026-11-04）

引擎在 quality 决策后新增卫生门：
- 扫描最终 answer + views；
- 若含模板泄漏/危险成功标记：
  - raw_answer_ready 保留；
  - answer_ready 强制 false；
  - reason 写入“答案卫生未过…”。

## 已验证
- 引擎 py_compile 通过；
- 卫生扫描单测通过；
- 真实 dialectic pack 仍含 ===WEB-NEED===，原本 ready=false，本门不改变其对外状态。

## 边界
- 没有真实“本可为 true 但被卫生门拦下”的样本；
- 因此只证明门存在并可编译，不证明已实际拦住一次 ready。
