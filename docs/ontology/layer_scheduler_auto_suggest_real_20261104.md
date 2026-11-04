# auto policy suggestion 真实 shadow 验证（2026-11-04）

- 问题：水的沸点是多少；
- 未设 DGTF_TRAVERSAL_POLICY / config；
- 引擎调用 select_policy → ascend；
- policy_source=auto_suggest；
- shadow=true；
- goal：start=0、end=1、traversed=[0,1]、reached_end=true；
- views=[0,1]；
- tokens=77012，calls=59；
- 质量 unverified；
- 证据：docs/layer_scheduler_auto_suggest_real_20261104.json。

## 边界
- 只 shadow 记录，不执行 enforce；
- 不证明建议正确，只证明建议进入真实运行。
