# 引擎 E10c 修复：answer_ready_reason 三出口同源 · Round 26（2026-11-20，App 2.15.97）

> 全量验收唯一 FAIL（e2e_app_local E10c）已修复并真跑验证：**18/18 通过**。

## 1. 问题

- `quality` / `decision_trace` / `answer_summary` 的 `answer_ready_reason` 不一致：
  · quality/answer_summary = 「逐层 solve gate 命中：契约覆盖=1.0；仍需外部验证…」
  · decision_trace = 兜底「未就绪：过程合同=未通过，原始就绪=否…」

## 2. 根因

引擎 V2.4.1 中两段代码先后改写不同出口：
1. `_apply_early_solve_payload()`（早期 solve 注入）把具体原因写入 quality/answer_summary，
   未同步 decision_trace；
2. `run()` 后段兜底 `_rr0` 从 decision_trace 取值（此时为空）→ 生成兜底文案并同步三出口；
3. 最终导出时 quality/answer_summary 仍保留第 1 步的具体值，decision_trace 保留兜底值。

## 3. 修复（引擎 V2.4.1 补丁，版本号保持不变；同步 SA port 副本）

| # | 位置 | 改动 |
|---|---|---|
| 1 | `_apply_early_solve_payload()` | early solve 注入时同时写 `decision_trace.answer_ready_reason` |
| 2 | 导出 packed 前（全量附录写入之前） | 增加幂等强一致不变量：取三出口第一个非空 reason，写回三出口；不改变任何判定语义 |

同一补丁应用到：`dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py`、
`dgtf_super_agent/src/dgtf_v2_port/engine/Meta-DGTF-V2.4.1.py`。

## 4. 验证

| 项 | 结果 |
|---|---|
| e2e_app_local 真跑（LLM 空闲） | **18/18 通过**：E10c ✓ 三出口同源，E15 墙钟 120.3s < 600s ✓ |
| 另一次真跑（LLM 繁忙） | E10c ✓；E15 墙钟 863s 超预算（环境负载，不是代码问题） |
| fast_gate | **37/37 PASS**（含 sa_kernel_port / integrity / engine_alignment） |
| app_version_check / audit_snapshot_numbers | OK / 23/23 |
| 版本 | App 2.15.97（引擎仍 V2.4.1，补丁记录见发布说明） |

## 5. 影响与后续

- 全量验收预期变为 PASS 48 / SKIP 1 / FAIL 0（e2e_app_local 转绿后）；
  可在 LLM 空闲窗口复跑完整验收确认（~32min，含 fused_full_chain 20.5min）。
- 该修复同时改善 App 产物索引/一致性面板读到的「为什么未就绪」口径：
  三个出口不再给出互相矛盾的原因。
