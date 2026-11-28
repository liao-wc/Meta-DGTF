# App V2.16.126（2026-11-28）

主题：全局混合模式动态路由修正 + 15 项全局兼容自检纳入最终验收。

## 本版改动

- **动态路由**：4B 快通道替换 0.5B 后，短算术/短事实不再被强制升级到 35B；
  只有长题干数学/多步复杂任务才加权到 35B。简单 `3+3` → 8081/4B，长架构题 → 8080/35B。
- **全局兼容自检**：新增 `scripts/hybrid_global_compat_check.py`（App/SA/引擎/快慢/检索/编排/无头/退役链 15 项）。
- **最终验收**：`hybrid_finalize.py` 增加第 4 步全局兼容，FINAL ACCEPTANCE = 冒烟 + D1–D10 + 全局兼容。
- **测试同步**：`test_workbuddy_deploy_mode.py` S4 短算术改为 4B 快通道断言；
  `test_hybrid_select_failover` 保持通过。
- **证据**：`docs/hybrid_global_compatibility_design_20261128.md`、
  `docs/reports/hybrid_global_capability_test_20261128.md`、`hybrid_global_compat_latest.json`。

## 验证

- `hybrid_global_compat_check.py`：PASS 15/15
- `fast_gate.py`：PASS 42 / FAIL 0
- `test_hybrid_live_failover.py`：PASS（kill 8080 → 回退 forge → 43.9s 恢复 → 回 llama）
- 四行冒烟：PASS 4/4
- SA 8 + 扩展 SA 7 + 混合/WorkBuddy 8：全部 PASS

## 兼容性

- App 2.16.125 → 2.16.126。
- legacy 判据/32 chat golden/11 层契约不变。
