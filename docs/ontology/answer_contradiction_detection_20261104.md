# 答案自相矛盾可检测（2026-11-04）

改进 `answer_integrity_audit`：
- 检查 clean=True 与 closure_gap/有缺口/遗留；
- 检查 达标层 4/4 与 缺口/gaps；
- 不再把“过程门 ✅ vs 对外 ready ❌”误判为矛盾（两者是不同门）。

结果：
- A/B/C 都命中 clean=True vs 缺口；
- C 还命中 4/4 达标 vs 缺口；
- clean_n=0。

证据：docs/answer_integrity_audit_latest.json。

## 边界
- 启发式；不是语义评审；
- 只提示矛盾位置，不自动改答案。
