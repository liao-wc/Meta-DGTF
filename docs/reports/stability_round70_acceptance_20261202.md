# 第70轮：完整验收 55 PASS / 1 SKIP / 5 FAIL，process_gate 已修

## 验收结果

- 61 步：PASS 55 / SKIP 1（fx_anchor 历史包缺失）/ FAIL 5。
- 已修：process_gate_guard —— 四层分母误含 E2E 夹具；
  按文档口径补充 E2E 夹具识别（不调阈值）：
  ratio 0.743 → 0.771 PASS，audit unrepaired=0。
- 已恢复：8773 shim（fused/e2e 服务前置）。

## 剩余 FAIL 与定位

1) graph_decode：8772 CUDA graph 捕获 IndexError，
   且 re_anchor 请求返回 503（_GeneratorContextManager 错误）——
   本地 LLM 服务/模型版本兼容问题；
2) auto_mode_local B9：引擎本轮 llm_calls=0（未调用本地模型）；
3) e2e_app_local E12/E14：同一原因，本地模型调用归因桶空；
4) fused_full_chain：23 PASS / 2 FAIL（同本地调用/版本相关）。

## 其余核心证据

- 全套测试 963/0；对话评测 36/36；app_selftest 626/0；
- P0/P1/P2 21/0；fast_gate 42/42；health warnings=[]；
- guard project_ok=True（低风险）。

## 结论

验收剩余项集中在本地 0.5B 服务的 graph/调用归因，非 SA 对话链路回归；
已记录为下一轮根治目标，先不动普通模式。