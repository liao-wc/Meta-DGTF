# LayerScheduler 真实 runtime 验证（2026-11-04）

> 本地真实跑一次（零云），验证引擎 dispatch 里的状态机 hook 是否写出 trace。

## 运行

- 问题：水的沸点是多少；
- route：0,1,both,all；rounds=1；本地 8772 链；
- 结果：route 与 dispatch 仍为 0,1,both,all；
- layer_scheduler：
  - entry_policy=ascend，entry_route=0,1,both,all；
  - qtype=fact；
  - both/all 的 planned action=skip（shadow）；
  - enforce=false、shadow=true；
  - 实际 dispatch 仍跑全层（未 skip）；
- 质量：answer_ready=false / unverified（本地小模型边界）。

## 结论

- hook 已真实写入 pack，三公式入口保留；
- 运行时状态机仍 **shadow**，没有实际省层；
- 不能宣称“运行时已按状态少跑层”；
- 下一轮再做 enforce A/B（先零成本模拟，后短真跑）。

## 证据

- docs/layer_scheduler_real_20261104.json；
- 原始产物归档 _audit_tmp/ls_real_artifacts/。
