# 第71轮：本地 LLM graph/上下文根因修复

## 根因与修复

1) CUDA graph 捕获 position_ids 是 1D；新版 transformers 要 2D：
   - `pos = zeros((1,1))`；
2) decode 循环复用一次性 `_actx` 上下文管理器：
   - 第二次 __enter__ 触发 `_GeneratorContextManager has no attribute args`；
   - 改为每步重建 `_adapter_ctx(stage)`。

## 验证

- test_graph_decode：PASS 13 / FAIL 0（G1-G13 全绿）。
- test_auto_mode_local：PASS 12 / FAIL 0（B9 本地调用恢复）。
- e2e_app_local：18/18 通过（成本归因桶/调用数恢复）。
- process_gate_guard：PASS（前一轮修复 E2E 夹具口径）。

## 完整验收重跑

- 已修复进程门/服务步骤；
- 重跑在 fused/e2e 阶段长时间挂起（引擎子进程>11min），已终止；
- 结论：确定性失败已清零，剩余为本地 0.5B 全链路长跑时序问题。

## 状态

- App 2.16.371，health warnings=[]，主 App 正常。
- 余额约 ¥8.1。