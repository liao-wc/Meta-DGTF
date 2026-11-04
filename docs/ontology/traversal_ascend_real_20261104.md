# ascend 真实起点/终点 + 自动 policy 跳（2026-11-04）

## ascend 真跑
- 问题：请从零解释什么是涌现；
- policy=ascend，route 0,1，enforce；
- 起点 0 → 1，终点 1；
- goal：traversed=[0,1]、reached_end=true；
- views=[0,1]；质量 unverified；tokens=80566，calls=60；
- 证据：docs/layer_scheduler_ascend_real_20261104.json。

## 自动 policy 跳（dialectic）
- auto_jump：
  - 1 后从 ascend 跳 descend；
  - 0 后从 descend 跳 ascend；
- 跳转写入 policy_path；
- 终点仍按入口 policy（dialectic→all）兑现；
- 引擎目前只记录跳转，不自动执行跳转后的层（C86 refuted）。
