# auto_suggest + enforce 真实验证（2026-11-04）

- 问题：现有框架应继续默认优先吗；
- 未设 DGTF_TRAVERSAL_POLICY；
- enforce on（DGTF_LAYER_SCHEDULER=on）；
- auto_suggest → descend；
- 实际执行：起点 1 → 终点 0；
- goal：start=1、end=0、traversed=[1,0]、reached_end=true；
- views=[1,0]；
- tokens=77220，calls=61；质量 unverified；
- 证据：docs/layer_scheduler_auto_enforce_real_20261104.json。

## 边界
- 只在 enforce 下执行；默认 shadow 仍不自动；
- App plan 只给建议，不自动切换；
- 质量未提升。
