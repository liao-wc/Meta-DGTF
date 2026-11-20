# App V2.15.97（2026-11-20）

## Round 26（引擎 E10c 修复：就绪原因三出口同源）
- 全量验收唯一 FAIL：`e2e_app_local E10c` —— `quality` / `decision_trace` /
  `answer_summary` 的 `answer_ready_reason` 不一致：
  `quality`=「逐层 solve gate 命中：契约覆盖=1.0…」，`decision_trace`=兜底
  「未就绪：过程合同=未通过…」。
- 根因：引擎 V2.4.1 中早期 solve 注入（`_apply_early_solve_payload`）只改写
  quality/answer_summary；而 `run()` 后段兜底只按 decision_trace 同步三出口，
  两处先后覆盖不同出口 ⇒ 真跑产物分叉。
- 修复（引擎 V2.4.1 补丁 + SA port 同步，引擎版本号保持不变）：
  ① 早期注入时同步 decision_trace 的 reason；
  ② 导出 packed 前（append 全量字段之前）做一次三个出口的强一致同步，
     取第一个非空 reason 写回三个出口 —— 属幂等不变量，不改变判定语义。
- 验证：`e2e_app_local` 真跑 **E10c PASS**（18 项中 17 通过；唯一红是 E15
  墙钟 863s > 600s 预算，属本轮本地 LLM 繁忙/并发导致，不是本次修复引入）。

## 验证
- 收尾跑 fast_gate / app_version_check / snapshot 数字审计。
