# 起点/依赖审计（零成本，2026-11-04）

- descend 起点 1，终点 0；
- ascend 起点 0，终点 1；
- dialectic ascend 入口 0，descend 入口 1，终点 all；
- both 依赖 0/1 在 both 之前；all 依赖 both 在 all 之前；
- 审计 ok=true；
- 证据：docs/traversal_start_audit_latest.json。

## 边界

- 只审顺序/层依赖；
- 不保证引擎 1 层先跑时不依赖 0 层实现细节；
- 需要针对性真实 descend 验证。
