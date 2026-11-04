# descend 真实起点/终点验证（本地 enforce，2026-11-04）

- 问题：现有框架应继续默认优先吗？
- policy=descend；route 0,1；enforce；
- 引擎起点重排后实际 1 → 0；
- goal：start=1、end=0、traversed=[1,0]、reached_end=true；
- views=[1,0]；dispatch 原记录仍 [0,1]（执行顺序由队列重排）；
- 质量：answer_ready=false / unverified；
- tokens=69906，calls=56；
- 证据：docs/layer_scheduler_descend_real_20261104.json。

## 中间 policy 跳转
- LayerScheduler.jump_policy(target) 已实现：
  - 记录 from/to、policy_path；
  - 终点仍按入口 policy 兑现；
- 单测：descend → ascend → dialectic，最终仍以 descend 的 0 为终点；
- 引擎目前没有自动 policy 跳转规则（C84 refuted）。
