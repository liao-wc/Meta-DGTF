# traversal 真实执行测试（2026-11-04）

> 目的：验证能否用 route 顺序直接执行 descend（1→0→both→all）。

## 实验

- 问题：现有框架是否应继续默认优先？；
- 请求：`--route 1,0,both,all`（descend）；
- 结果：route 记录为 [1,0,both,all]，但 dispatch.order / ran 实际仍是 [0,1,both,all]；
- 过程 fidelity 1.0，hard_failures 0；答案 ready=false。

## 结论

- 引擎把 route 当“要跑哪些层”的集合，不按顺序执行；
- 仅改 CLI 顺序**不能**实现 descend/ascend/dialectic 三种真实路径；
- 三种 traversal 若要真执行，必须改引擎层序/调度状态机（不只是一行参数）；
- 因此 C30（三种 traversal 已实际执行）保持 refuted；新增 C32（route 顺序可执行 traversal）refuted。

## 证据

- docs/traversal_execution_test_20261104.json；
- 原始产物归档：_audit_tmp/traversal_descend_artifacts/。
