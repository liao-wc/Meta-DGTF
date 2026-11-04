# 真实 add-layer 验证（enforce，2026-11-04）

> 本地真实短跑，验证引擎 dispatch 队列能实际执行状态机 add 的层。

## 输入

- 问题：请综合给出最终决策；
- 初始 route：0,1；
- `DGTF_LAYER_SCHEDULER=on`（enforce）；
- 本地 8772 链路。

## 结果

- 初始 dispatch：0,1；
- 状态机 add：both → all；
- 实际执行：
  - 0 run → 1 run → both add/run → all add/run；
- 最终 views：0,1,both,all；
- tokens=103310，calls=73，bad_json=16；
- 质量：answer_ready=false / unverified（答案为空）。

## 结论

- **C71 改为 mechanism**：enforce 确实按状态增加并执行了缺失层；
- 但 **质量未提升**（本地 503/空答案），不能宣称 add 改善质量；
- rounds=1 与 token 成本仍未校准；
- 下一轮应修本地服务 503，再比较 add 前后的质量。

## 证据

- docs/layer_scheduler_add_real_20261104.json；
- 原始产物归档 _audit_tmp/ls_add_real_artifacts/。
